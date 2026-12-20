import os

import arrow

from routine.common.base import BaseConfigTask, DictObj
from routine.common.database import DatabaseFactory, EBase, DbOperators, send_message
from routine.common.serialize import SerializeFactory
from routine.common.logger import logger
from routine.common.office import ExcelFactory
from routine.common.task.model import MailModel
from routine.common.utils.public import str_format
from routine.common.utils.sendemail import Email, EmailServer
from routine.conf.settings import (EXCEL_BUILD_PATH, MAIL_CONFIG,
                                   MAIL_TEMPLATE, SQL_XML_PATH, EXCEL_TEMPLATE_PATH)


class AutoMail(BaseConfigTask):
    def __init__(self) -> None:
        
        self.db = DatabaseFactory.create_connect(EBase.WORK_WK_KAFKAACT)

        self.do = DbOperators(
            EBase.WORK_WK_KAFKAACT,
            SerializeFactory.create_serialize(os.path.join(SQL_XML_PATH, "tools", "auto_mail.xml"))
        )

        self.emailServer = EmailServer(**MAIL_CONFIG)

        super(BaseConfigTask, self).__init__()
    
    def start(self):
        return super().start()

    def deal_auto_task(self):
        """处理自动邮件任务
        """
        tasks = self.do.select("auto_tasks", dict_form=True)

        logger.info(f"本次需要处理的邮件任务有{len(tasks)}条")

        for task in tasks:
            task_id = task["task_id"]
            task_name = task["task_name"]
            interval = task["interval"]
            serial_numbers = task["rsrv_info2"]

            logger.info(f"执行邮件任务：{task_id}-{task_name!r}")

            try:
                self.deal_task_by_id(task_id)
                params = [interval, 'ok', task_id]
                message = f"邮件任务{task_id}-{task_name}执行成功！"
            except Exception as e:
                logger.error(f"自动邮件任务{task_id}处理报错：{str(e)!r}")
                params = [interval, str(e), task_id]
                message = f"邮件任务{task_id}-{task_name}执行失败，请人工核查！{str(e)}"
            finally:
                self.do.execute("update_result", params=params)
                logger.info(message)

            # 发送短信
            try:
                number_list = serial_numbers.split(',')
                send_message(number_list, message)
            except Exception as e:
                logger.warning(f"邮件任务{task_id}-{task_name}提醒短信发送失败：{str(e)!r}")

        logger.info("本次邮件任务执行结束！")

    def deal_task_by_id(self, task_id: int) -> None:
        """按任务ID处理邮件任务

        Args:
            task_id (int): 任务ID
        """
        mails = self.do.select("mail_by_id", params=[task_id], dict_form=True)
        for mail in mails:
            subject = mail["subject"]
            logger.debug(mail)
            # 生成附件
            files = self.create_file(task_id)

            # 是否发送邮件
            if mail["send_flag"] is not None and mail["send_flag"] == '0':
                logger.info(f"自动邮件任务{task_id}，主题{subject!r}配置不发送！")
                continue
                
            # 生成邮件正文表格
            table = self.create_table(task_id)
                
            email = Email()
            email.set_content(MailModel(DictObj(mail)), MAIL_CONFIG['user'], MAIL_TEMPLATE, table)
            for filename in files:
                email.add_file(filename)
            self.emailServer.send_mail(email)
        
    def create_file(self, task_id: int) -> list:
        """生成邮件附件文件

        Args:
            task_id (int): 任务ID

        Returns:
            list: 附件名称列表(含路径)
        """
        file_infos = self.do.select("mail_files", params=[task_id], dict_form=True)

        mail_list = []
        last_file = ""
        for file_info in file_infos:
            sql = file_info["file_sql"]
            excel_template = file_info["file_name_temp"]
            sheet_index = file_info["file_sheet"]
            start_row = file_info["start_row"]
            start_col = file_info["start_col"]
            file_name = file_info["file_name"]

            if not sql:
                raise Exception("sql语句配置不能为空！")
            
            if not excel_template:
                raise Exception("excel模板配置不能为空！")

            if sheet_index is None or start_col is None or start_row is None:
                raise Exception("sheet索引、开始行号、开始列号配置不能为空！")
        
            data = self.db.select(sql)
            if not data:
                continue

            # 文件名称
            if file_name:
                new_file = str_format(file_name)
            else:
                file_split = excel_template.split('.')
                file_split.insert(-1, arrow.now().format("YYYYMMDDHHmmss"))
                new_file = '.'.join(file_split)

            # 多文件生成切换
            if new_file == last_file:
                open_file = os.path.join(EXCEL_BUILD_PATH, new_file)
            else:
                open_file = os.path.join(EXCEL_TEMPLATE_PATH, excel_template)

            excel = ExcelFactory.create_excel(open_file)
            excel.write_by_cell(sheet_index, excel.calculate_cell(start_row, start_col), data)
            excel.save(os.path.join(EXCEL_BUILD_PATH, new_file))

            last_file = new_file
            mail_list.append(os.path.join(EXCEL_BUILD_PATH, new_file))

        # 返回时去重
        return list(set(mail_list))

    def create_table(self, task_id: int) -> str:
        """生成邮件正文表格

        Args:
            task_id (int): 任务ID

        Returns:
            str: 表格的html字符串
        """
        table_infos = self.do.select("mail_tables", params=[task_id],dict_form=True)

        if not table_infos:
            return ""

        table_str = ""
        for table in table_infos:
            sql = table["file_sql"]
            if not sql:
                raise Exception("sql语句配置不能为空！")

            data_list = self.db.select(sql)

            table_str += '<table class="gridtable">'

            # 表头
            table_str += "<tr>"
            for column_name in self.db.headers():
                # 自定义列宽
                table_str +=  f"<th>{str(column_name)}</th>"
            table_str += "</tr>"

            # 数据
            for row in data_list:
                table_str += "<tr>"
                for value in row:
                    table_str += f"<td>{str(value)}</td>" if value is not None else ''
                table_str += "<tr>"

            table_str +="</table>"
            table_str += "<br>"

        return table_str


if __name__ == "__main__":
    am = AutoMail()
    am.deal_auto_task()