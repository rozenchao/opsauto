import csv
import enum
import importlib
import os
import re
import traceback
from dateutil import tz

import arrow

from routine.common.base import BaseConfigTask, BaseModel, BaseStatus, DictObj, BaseSerialize
from routine.common.database import DatabaseFactory, EBase, send_message
from routine.common.logger import logger
from routine.common.office import ExcelFactory
from routine.common.utils.public import str_format, zip_file
from routine.common.utils.sendemail import Email, EmailServer
from routine.conf.settings import (EXCEL_BUILD_PATH, EXCEL_TEMPLATE_PATH,
                                   MAIL_CONFIG, MAIL_TEMPLATE)


class TaskStatus(enum.Enum):
    """任务状态枚举，对应任务配置文件中的值
    """
    DEAL_SUCCESS = '1'  # 执行成功
    DEAL_FAIL = '2'  # 执行失败
    DEAL_HANDEL = '3'  # 手工执行
    DEALING = '9'  # 执行中


class TaskPrepareStatus(BaseStatus):
    """任务准备状态
    """
    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()

        # arrow.get获取的时间默认是UTC时间，replace替换成本地时区。arrow.now()获取的是北京时区时间，
        if ( task_model.status == TaskStatus.DEAL_SUCCESS.value \
                or task_model.status == TaskStatus.DEAL_FAIL.value ) \
                and arrow.get(task_model.next_date, 'YYYY-MM-DD HH:mm:ss').replace(tzinfo=tz.tzlocal()) < arrow.now():
            
            logger.info(f"{task_model.name!r}启动处理")
            serialize.modify_node('status', TaskStatus.DEALING.value)
            serialize.modify_node('resultInfo', '处理中')
            serialize.modify_node('lastDate', arrow.now().format('YYYY-MM-DD HH:mm:ss'))
            serialize.save()
            return TaskProcStatus()
        else:
            return TaskEndStatus()
    

class TaskProcStatus(BaseStatus):
    """执行配置存储过程
    """
    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()
        if task_model.procs is None:
            return TaskClassStatus()
        
        try:
            for proc in task_model.procs:
                self.callproc(proc)

            return TaskClassStatus()
        except Exception as e:
            logger.error(traceback.format_exc())
            return TaskFailStatus(str(e))

    def callproc(self, proc: DictObj) -> None:
        """执行存储过程

        Args:
            proc (DictObj): 存储过程配置
        """
        if not proc.base:
            raise Exception('未配置存储过程名称！')
        
        base = EBase(int(proc.base)) if proc.base else EBase.WORK_WK_KAFKAACT
        name = proc.name
        logger.debug(f'数据库配置：{base}')
        db = DatabaseFactory.create_connect(base)
        
        # 组装存储过程参数
        params = []
        if proc.inp:
            params.extend([str_format(param.value) for param in proc.inp])
        
        if proc.outp:
            params.extend([db.declareNumber() if param.type == 'number' else db.declareVarchar() for param in proc.outp])

        logger.debug(f'存储过程：{name}，参数：{params}')
        db.callproc(name, params)
        
        # 根据配置文件检查结果
        if proc.outp:
            proc.outp.reverse()
            for index, param in enumerate(proc.outp):
                if param.value:
                    param_value = int(param.value) if param.type == 'number' else param.value
                    if params[-(index+1)].getvalue() != param_value:
                        raise Exception(f'存储过程结果报错，返回结果如下，{params}')
        logger.debug(f'{name}执行结果：{params}')


class TaskClassStatus(BaseStatus):
    """执行任务class状态
    """
    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()
        if task_model.task_class is None:
            return TaskExcelStatus()
        
        try:
            # 从文件中取配置的class
            module_name = '.'.join(task_model.task_class.split('.')[0:-1])
            class_name = task_model.task_class.split('.')[-1]
            # 加载模块
            lib = importlib.import_module(module_name)
            # 实例化对象并调用
            task: BaseConfigTask = getattr(lib, class_name)()
            task.start()
                
            return TaskExcelStatus()
        except Exception as e:
            logger.error(traceback.format_exc())
            return TaskFailStatus(str(e))


class TaskExcelStatus(BaseStatus):
    """导出excel
    """
    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()
        if task_model.excels is None:
            return TaskCsvStatus()
        
        try:    
            for excel in task_model.excels:
                self.build_excel(excel)
              
            return TaskCsvStatus()
        except Exception as e:
            logger.error(traceback.format_exc())
            return TaskFailStatus(str(e))
    
    def build_excel(self, excel: BaseModel) -> None:
        # 检查配置信息
        if not excel.template:
            raise Exception('未查询到EXCEL模板配置信息')

        if not excel.sheets:
            raise Exception('未查询到sheet配置信息')

        # 生成excel
        xlsx = ExcelFactory.create_excel(os.path.join(EXCEL_TEMPLATE_PATH, excel.template))

        for sheet in excel.sheets:
            if sheet.index is None:
                raise Exception('未查询到sheet页索引配置！')

            if sheet.sql is None:
                raise Exception('未查询到获取数据sql语句配置!')
            
            if sheet.cell is None:
                raise Exception('未查询到起始cell配置!')

            base = EBase(int(sheet.base)) if sheet.base else EBase.WORK_WK_KAFKAACT
            db = DatabaseFactory.create_connect(base)
            data = db.select(str_format(sheet.sql))
            xlsx.write_by_cell(sheet_index=int(sheet.index), cell=sheet.cell, data=data)

            # 模板中有图表的sheet页，重写sheet页名字生成的文件有问题，所以有图表的sheet页不要重写名称
            if sheet.sheetName is not None:
                xlsx.modify_sheet_name(int(sheet.index), sheet.sheetName)

        # 添加图表
        if excel.charts:
            for chart in excel.charts:
                xlsx.add_line_chart(sheet_index=chart.index,
                                    title=chart.title,
                                    title_y=chart.title_y,
                                    title_x=chart.title_x,
                                    width=chart.width,
                                    height=chart.height,
                                    y_min= chart.y_min if chart.y_min else 0,
                                    y_max=chart.y_max if chart.y_max else 0,
                                    data = chart.data,
                                    categorie=chart.categorie,
                                    cell=chart.cell)
        
        # 文件名称，如果没有配置fileName，则使用模板文件名字加上当前时间戳来命名新文件
        if excel.file_name:
            excel_name = excel.file_name
        else:
            file_split = excel.template.split('.')
            file_split.insert(-1, arrow.now().format('YYYYMMDDHHmmss'))
            excel_name = '.'.join(file_split)
        
        xlsx.save(os.path.join(EXCEL_BUILD_PATH, excel_name))


class TaskCsvStatus(BaseStatus):
    """导出csv
    """
    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()
        if task_model.csvs is None:
            return TaskMailStatus()
        
        try:      
            for csv_ in task_model.csvs:
                self.build_csv(csv_)
            return TaskMailStatus()
        except Exception as e:
            logger.error(traceback.format_exc())
            return TaskFailStatus(str(e))

    def build_csv(self, csv_: DictObj) -> None:
        if csv_.sql is None:
            raise Exception('未查询到获取数据sql语句配置')

        base = EBase(int(csv_.base)) if csv_.base else EBase.WORK_WK_KAFKAACT
        file_name = str_format(csv_.fileName) if csv_.fileName is not None \
            else arrow.now().format('YYYYMMDDHHmmss') + '.csv'

        encoding = csv_.encoding if csv_.encoding else "UTF-8"

        db = DatabaseFactory.create_connect(base)
        result_list = db.select(str_format(csv_.sql), headers=True)
        with open(os.path.join(EXCEL_BUILD_PATH, file_name), 'w', encoding=encoding, newline='') as cf:
            csv_write = csv.writer(cf)
            csv_write.writerows(result_list)


class TaskMailStatus(BaseStatus):
    """发送邮件
    """
    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()
        if task_model.mails is None:
            return TaskSuccessStatus()
        
        try:      
            for mail in task_model.mails:
                self.send_mail(mail)
            return TaskSuccessStatus()
        except Exception as e:
            logger.error(traceback.format_exc())
            return TaskFailStatus(str(e))

    def send_mail(self, mail: BaseModel) -> None:
        """发送邮件
        """
        
        if mail.subject is None:
            raise Exception('未配置邮件主题！')

        if mail.to is None:
            raise Exception('未配置邮件发送人员！')

        # 正文表格
        mail_table = self.load_mail_table(mail.tables)

        # 正文内容自定义替换
        mail.content = self.load_mail_content(mail)
        logger.debug(mail.content)

        # 生成邮件
        email = Email()
        email.set_content(mail, 
                          MAIL_CONFIG['user'],
                          MAIL_TEMPLATE,
                          mail_table)
        # 添加附件
        if mail.mail_file is not None:

            file_list = [os.path.join(EXCEL_BUILD_PATH, filename) for filename in mail.mail_file.split(',')]
            if mail.is_zip: # 压缩文件
                number_list = mail.zip_notice_number.split(',') if mail.zip_notice_number is not None else []
                zip_name = mail.zip_file if mail.zip_file is not None else '{this_second}.zip'
                zip_name = os.path.join(EXCEL_BUILD_PATH, zip_name)
                passwd = zip_file(file_list, zip_name, mail.is_pwd)
                if passwd and number_list:
                   send_message(number_list, f'{mail.subject}邮件附件解压密码：{passwd}') 

                email.add_file(zip_name)
            else: # 直接添加附件
                for filename in file_list:
                    email.add_file(filename)

        # 发送邮件
        server = EmailServer(**MAIL_CONFIG)
        server.send_mail(email)

    def load_mail_table(self, tables: list) -> str:
        """生成邮件正文表格

        Args:
            table (list): 表格配置信息
        """
        table_str = ''

        if not tables:
            return table_str
        
        for table in tables:
            if table.sql is None:
                raise Exception('生成表格时未查询到sql语句配置')
            base = EBase(int(table.base)) if table.base else EBase.WORK_WK_KAFKAACT
            db = DatabaseFactory.create_connect(base)
            data_list = db.select(table.sql)

            # 生成表格html
            table_str += table.explain + '<br>' if table.explain is not None else ''
            table_str += '<table class="gridtable">'
            # 表头
            table_str += '<tr>'
            for index, column_name in enumerate(db.headers()):
                # 自定义列宽
                width = getattr(table, f'col{index}', None)
                table_str +=  f'<th>{str(column_name)}</th>' if width is None else f'<th width="{width}">{str(column_name)}</th>'
            table_str += '</tr>'

            # 表数据 
            for row in data_list:
                table_str += '<tr>'
                for value in row:
                    table_str += f'<td>{str(value)}</td>' if value is not None else '<td></td>'
                table_str += '</tr>'
            table_str += '</table>'
            table_str += '<br>'
        logger.debug(table_str)
        return table_str

    def load_mail_content(self, mail: BaseModel) -> str:
        """替换邮件正文自定义数据

        Args:
            mail (BaseModel): 邮件配置信息

        Returns:
            str: 替换后邮件正文
        """
        # 提取正文配置中的自定义信息
        p = re.compile(r'[{](.*?)[}]', re.S)
        key_list = re.findall(p, mail.content)

        replace_info = {}
        for key in key_list:
            value_list = getattr(mail.data, key, None)
            if value_list is None:
                replace_info[key] = 'None'
                continue

            value_obj = value_list[0]
            if value_obj.sql is None:
                raise Exception(f'{key}标签未配置sql！')

            base = EBase(int(value_obj.base)) if value_obj.base else EBase.WORK_WK_KAFKAACT
            db = DatabaseFactory.create_connect(base)
            data = db.select(str_format(value_obj.sql))
            replace_info[key] =  data[0][0] if data else 'None'

        return mail.content.format(**replace_info)


class TaskSuccessStatus(BaseStatus):
    """任务成功状态
    """
    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()

        # 计算任务耗时时间
        try:
            # logger.debug(f"{task_model.name!r}，开始时间：{task_model.last_date}")
            time_diff = 0
            time_diff = arrow.now() - arrow.get(task_model.last_date, 'YYYY-MM-DD HH:mm:ss').replace(tzinfo=tz.tzlocal())
        except:
            ...

        serialize.modify_node('status', TaskStatus.DEAL_SUCCESS.value)
        serialize.modify_node('resultInfo', 'ok')
        # 修改下次执行时间
        serialize.modify_node('lastDate', arrow.now().format('YYYY-MM-DD HH:mm:ss'))
        serialize.modify_node('nextDate', task_model.new_next_data)
        serialize.save()

        # 发送短信
        if task_model.serial_number:
            message = task_model.message + "ok"
            send_message(task_model.serial_number.split(','), message)
        
        logger.info(f"{task_model.name!r}处理成功，耗时：{round(time_diff.total_seconds(), 2)}s")
        return TaskEndStatus()


class TaskFailStatus(BaseStatus):
    """任务失败状态
    """
    def __init__(self, failedMsg: str) -> None:
        self.failedMsg = failedMsg

    def exec(self, serialize: BaseSerialize) -> any:
        task_model = serialize.to_model()
        serialize.modify_node('status', TaskStatus.DEAL_FAIL.value)
        serialize.modify_node('resultInfo', self.failedMsg)
        # 修改下次执行时间
        serialize.modify_node('lastDate', arrow.now().format('YYYY-MM-DD HH:mm:ss'))
        serialize.modify_node('nextDate', task_model.new_next_data)
        serialize.save()

        # 发送短信
        if task_model.serial_number:
            message = task_model.message + self.failedMsg.replace("'", "''")
            logger.info(f"{task_model.serial_number} 发送短信内容：{message}")
            send_message(task_model.serial_number.split(','), message)

        logger.info(f"{task_model.name!r}处理失败：{self.failedMsg}")
        return TaskEndStatus()


class TaskEndStatus(BaseStatus):
    """任务结束状态
    """
    def exec(self, serialize: BaseSerialize) -> any:
        return None