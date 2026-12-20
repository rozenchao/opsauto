import datetime
import os

from routine.common.database import DatabaseFactory, EBase
from routine.common.logger import logger
from routine.common.office import ExcelFactory
from routine.common.utils.public import load_csharp_dll
from routine.conf.settings import (EXCEL_BUILD_PATH, EXCEL_TEMPLATE_PATH,
                                   WORK_PATH)


class UnifyWeb:
    def __init__(self):
        # 本次任务导出excel的子目录
        self.son_path = datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')

        # 修改excel自定义属性dll
        self.csharp_dLL = os.path.join(WORK_PATH, 'lib/csharp/unifyExcel/ExcelDll.dll')
        self.csharp_namespace = 'ExcelDll'
        # 文件大小
        self.size = 5000

    def deal_by_id(self, task_id) -> None:
        """按任务配置执行

        Args:
            task_id (int): 任务编码
        """
        db = DatabaseFactory.create_connect(EBase.WORK_WK_HABILDB1)
        logger.info(f'读取任务{task_id}配置')
        # 读取任务配置
        task_sql = f"select * from work_wk.td_l_acct_excel_task where task_id = {task_id} order by seq_no"
        task_list = db.select(task_sql, dict_form=True)
        if len(task_list) == 0:
            logger.warning(f'未查询到任务配置信息！')
            return 
        
        # 导入c# dll
        logger.info('加载csharp DLL')
        lib = load_csharp_dll(self.csharp_dLL, self.csharp_namespace)
        excel_instance = lib.Excel()

        # 检查子目录
        if not os.path.exists(os.path.join(EXCEL_BUILD_PATH, self.son_path)):
            os.mkdir(os.path.join(EXCEL_BUILD_PATH, self.son_path))

        # 按配置逐个生成excel
        for task in task_list:
            seq_no = task['seq_no']
            sql = task['sql']
            template = task['excel_template']
            cell = task['cell']
            excel_type = task['excel_type']
            logger.info(f'导出子任务{seq_no}数据，数据类型：{excel_type}')
            file_list = self.import_excel(sql, template, cell)

            if excel_type is not None:
                type_sql = f'''
                select '{{"version":"'||a.version||'","tableName":"'||a.table_name||'","dbType":"'||a.db_type||'"}}'
                from td_l_acct_excel a 
                where a.excel_type = '{excel_type}' 
                and sysdate between start_date and end_date
                '''
                propertys = db.select(type_sql)
                if len(propertys) == 0:
                    raise Exception(f"{excel_type}未配置excel自定义属性参数！")
                elif len(propertys) > 1:
                    raise Exception(f"{excel_type}配置excel自定义属性参数有多条！")
                
                logger.info(f'导出文件：{file_list}')
                if file_list:
                    for filename in file_list:
                        logger.info(f'添加自定义属性：{filename}')
                        excel_instance.SpireExcelCustom(os.path.join(EXCEL_BUILD_PATH, self.son_path, filename), propertys[0][0])
        logger.info(f'处理完毕，导出文件目录：{os.path.join(EXCEL_BUILD_PATH ,self.son_path)}')

        # 自动打开文件夹
        if os.path.exists(os.path.join(EXCEL_BUILD_PATH ,self.son_path)):
            os.startfile(os.path.join(EXCEL_BUILD_PATH ,self.son_path))
    
    def import_excel(self, sql, template, cell) -> list:
        """导出excel

        Args:
            sql (str): 导出语句
            template (str): excel模板文件
            cell (str): 开始写数据的单元格
        """
        db = DatabaseFactory.create_connect(EBase.WORK_WK_HABILDB1)

        try:
            data_list = db.select(sql)
        except Exception as e:
            logger.error(f"导出语句执行报错：{str(e)}")
            raise Exception(f"导出语句执行报错：{str(e)}")

        if len(data_list) == 0:
            return []
        
        # 由于一体化页面一次最多只能导入5000条数据，生成文件时按5000对数据进行分割
        start = 0
        index = 0
        file_list = []
        while(start < len(data_list)):
            index += 1
            end = start + self.size
            tmp_data_list = data_list[start:end]
            start += self.size

            xlsx = ExcelFactory.create_excel(os.path.join(EXCEL_TEMPLATE_PATH, template))
            xlsx.write_by_cell(0, cell, tmp_data_list)
            # 使用时间戳生成新的文件，文件名：模板名称-index-时间戳.xlsx
            str_list = template.split('.')
            str_list.insert(-1, str(index))
            str_list.insert(-1, datetime.datetime.now().strftime('%H%M%S%f'))
            filename = '-'.join(str_list[:-1]) + '.xlsx'
            # 保存
            xlsx.save(os.path.join(EXCEL_BUILD_PATH, self.son_path, filename))
            file_list.append(filename)
        return file_list


class UnifyBatchTrans:
    """批量转账
    """
    def __init__(self, batch_id: int) -> None:
        # 批次号
        self.batch_id = batch_id

        self.db = DatabaseFactory.create_connect(EBase.WORK_WK_KAFKAACT)

    def deal(self):
        logger.info(f'开始处理，批次号：{self.batch_id}')
        
        # 检查是否有待处理的数据
        sql = f"select count(1) from work_wk.tf_l_trans_batch_file where batch_id = {self.batch_id} and on_result_code = 999"
        cnt = self.db.select(sql)[0][0]
        logger.info(f'待处理数据{cnt}条')
        if cnt == 0:
            logger.info('无处理数据，退出')
            return

        # 初始化
        logger.info('清空结果表...')
        self.init_tab()
        # 转账
        logger.info('转账处理...')
        self.batch_trans()
        # 导出结果
        logger.info('导出处理结果...')
        self.export_excel()

    def init_tab(self):
        """初始化数据库表
        """
        sql = '''
        truncate table tf_f_accountdeposit_tran;
        truncate table tf_b_paylog_tran;
        truncate table tf_b_accesslog_tran;
        truncate table tf_b_chargerelation_tran;
        truncate table tf_b_paylog_chk_tran;
        truncate table tf_b_deratelatefeelog_tran;
        '''
        self.db.execute_series(sql)

        sql = f'''
        insert into tf_f_accountdeposit_tran
        select ACCT_BALANCE_ID, ACCT_ID, USER_ID, DEPOSIT_CODE, DEPOSIT_MONEY, INIT_MONEY, MONEY, LIMIT_MONEY, LIMIT_MODE, LIMIT_LEFT, INVOICE_FEE, PRINT_FEE, START_CYCLE_ID, END_CYCLE_ID, START_DATE, END_DATE, OWE_FEE, VALID_TAG, FREEZE_FEE, PRIVATE_TAG, EPARCHY_CODE, BACKUP_INFO, ROLL_BACK_INFO, VERSION_NO, ACTION_CODE, OPEN_CYCLE_ID, UPDATE_TIME, RSRV_INFO1, RSRV_INFO2, RSRV_FEE1, RSRV_FEE2, ACTIVE_TIME, DRECV_FEE1, DRECV_FEE2, PROVINCE_CODE, null
          from d_acts.tf_f_accountdeposit a
        where a.acct_balance_id in (
          select IN_BALANCE_OUT from tf_l_trans_batch_file where batch_id = {self.batch_id}
          union
          select IN_BALANCE_IN from tf_l_trans_batch_file where batch_id = {self.batch_id} )
        '''
        self.db.execute(sql)

    def batch_trans(self):
        """执行批量转账存储过程
        """
        proc_name = 'p_l_trans_batch_file'
        result_code = self.db.declareNumber()
        result_info = self.db.declareVarchar()
        params = [self.batch_id, result_code, result_info]

        self.db.callproc(proc_name, params)

        message = f"批量转账存储过程执行完毕，执行结果：{result_info.getvalue()}"
        logger.info(f'{message}')
        if result_code.getvalue() != 0:
            raise Exception('存储过程执行报错，不再导出文件！')

    def export_excel(self):
        """导出一体化运维平台使用的excel文件
        """
        u  = UnifyWeb()
        u.deal_by_id(888888)
                


if __name__ == '__main__':
    u = UnifyWeb()
    u.dealById(1308758001)