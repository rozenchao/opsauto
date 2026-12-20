import os
import re

from routine.common.base import BaseConfigTask
from routine.common.logger import logger
from routine.common.sftp import FtpTool
from routine.common.utils.public import DATE_CONST, gunzip_file
from routine.common.utils.sqlload import LoadIn
from routine.common.utils.datax import DbReader, GbaseWriter, OracleReader2CsvWriter
from routine.common.database import  DbOperators
from routine.common.serialize import SerializeFactory
from routine.conf.settings import HOST_INFO, EBase, SQL_LOAD_OUT_PATH, SQL_XML_PATH


class IctImport(BaseConfigTask):
    def __init__(self) -> None:
        self.cycle_id = DATE_CONST.last_cycle

        # 本次是否有入库文件
        self.deal_bool = False

        # 远程主机信息
        self.host_info = HOST_INFO["ict_new"]
        self.remote_dir = "/qdata5/henan_wp"

        # 本地目录
        self.son_dir = os.path.join("ict_import", self.cycle_id)
        self.local_dir = os.path.join(SQL_LOAD_OUT_PATH, self.son_dir)

        # 入库连接
        self.dblink = EBase.WORK_WK_19C
        self.dblink_history = EBase.QUERY_GBASE_73
        self.sql_xml = os.path.join(SQL_XML_PATH, "acct", "ictimport.xml")

        # 取文件规则
        self.getfile_re = f"DWD_M_ACC_HZ_(.*)_{self.cycle_id}_1_076_(.*)"
        # self.getfile_re = f"DWD_M_ACC_HZ_CB_OWE_{self.cycle_id}_1_076_(.*)"

        # 只处理gz文件规则
        self.dealfile_re = f"(.*)_{self.cycle_id}_1_076_(.*).gz"

        # 检查文件后缀，检查文件是否可处理
        self.chkfile_re = ".MD5"

        # 文件入库配置
        self.datatype = {
            # cbss通服欠费明细
            'DWD_M_ACC_HZ_CB_OWE': {
                'tablename': 'dwd_m_acc_p_al_bd_cb_owe',
                'base': self.dblink,
                'columns': 'SOURCE_OF_BILL,EPARCHY_NAME,ACCRUAL_MONTH,BILLING_MONTH,USER_NUMBER,CUSTOMER_CLASSIFICATION,USER_ATTRIBUTE,USER_NETWORK,ACCOUNT_CODE,DEVELOPMENT_CHANNEL_CODING,DEVELOPMENT_CHANNEL_NAME,ARREARS,ACCRUED_EXPENSES,CUSTOMER_NAME,NAME_OF_DISTRICT_AND_COUNTY,USER_ID,ACCOUNT_IDENTIFICATION,CUSTOMER_IDENTIFICATION,BELONGING_CITY_CODE,ACCOUNT_OPENING_CHANNEL,BRAND_CODE,PRODUCT_CODE,ORIGINAL_USER_NETWORK,CITY_CODE,PAYMENT_CYCLE,SIGN_OFF,NAME_OF_DEVELOPER,CELL_PHONE_NUMBER,CHANNEL_TYPE,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [36]
            },
            # cbss通服计提明细
            'DWD_M_ACC_HZ_CB_PROVISION': {
                'tablename': 'dwd_m_acc_p_al_bd_cb_prvs',
                'base': self.dblink,
                'columns': 'SOURCE_OF_BILL,EPARCHY_NAME,ACCRUAL_MONTH,BILLING_MONTH,PAYMENT_PERIOD,USER_NUMBER,CUSTOMER_CLASSIFICATION,USER_ATTRIBUTE,USER_NETWORK,ACCOUNT_CODE,BILL_COST,ACCRUED_BALANCE,CURRENT_ACCRUED_EXPENSES,WITHDRAWAL_TIME,OPERATOR,DISTRICT_AND_COUNTY,USER_ID,DEVELOPMENT_CHANNEL_CODING,DEVELOPMENT_CHANNEL_NAME,NAME_OF_DEVELOPER,CELL_PHONE_NUMBER,CHANNEL_TYPE,ACCOUNT_IDENTIFICATION,CUSTOMER_IDENTIFICATION,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [31]
            },
            # cbss通服核销明细
            'DWD_M_ACC_HZ_CB_WOFF': {
                'tablename': 'dwd_m_acc_p_al_bd_cb_woff',
                'base': self.dblink,
                'columns': 'SOURCE_OF_BILL,EPARCHY_NAME,VERIFICATION_MONTH,BILLING_MONTH,USER_NUMBER,CUSTOMER_CLASSIFICATION,USER_ATTRIBUTE,USER_NETWORK,ACCOUNT_CODE,BILL_COST,VERIFICATION_FLOW,WRITE_OFF_INITIATING_EXPENSES,WRITE_OFF_ACTUAL_EXPENSES,VERIFICATION_TIME,OPERATOR,AUDITOR,AUDIT_STATUS,USER_ID,ACCOUNT_IDENTIFICATION,CUSTOMER_IDENTIFICATION,DISTRICT_COUNTY_CODE,NAME_OF_DISTRICT_AND_COUNTY,DEVELOPMENT_CHANNEL_CODING,DEVELOPMENT_CHANNEL_NAME,NAME_OF_DEVELOPER,CELL_PHONE_NUMBER,CUSTOMER_NAME,CHANNEL_TYPE,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [35]
            },
            # cbss通服核销回收明细
            'DWD_M_ACC_HZ_CB_WOFRECOVERY': {
                'tablename': 'dwd_m_acc_p_al_bd_cb_woff_rc',
                'base': self.dblink,
                'columns': 'SOURCE_OF_BILL,EPARCHY_NAME,BILLING_MONTH,RECYCLING_MONTH,USER_NUMBER,CUSTOMER_CLASSIFICATION,USER_ATTRIBUTE,USER_NETWORK,ACCOUNT_CODE,COST_RECOVERY,RECOVERY_TIME,USER_ID,DISTRICT_COUNTY_CODE,NAME_OF_DISTRICT_AND_COUNTY,DEVELOPMENT_CHANNEL_CODING,DEVELOPMENT_CHANNEL_NAME,NAME_OF_DEVELOPER,CELL_PHONE_NUMBER,ACCOUNT_IDENTIFICATION,CUSTOMER_IDENTIFICATION,CHANNEL_TYPE,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [28]
            },
            # ict欠费明细
            'DWD_M_ACC_HZ_ICT_OWE': {
                'tablename': 'dwd_m_acc_p_al_bd_ict_owe',
                'base': self.dblink,
                'columns': 'USER_PROVINCE,USER_CITY,STATISTICAL_MONTH,BILLING_MONTH,ITEM_CODE,PROJECT_MANAGER,CONTRACT_NO,CLAUSE_NO,BUSINESS_TYPE_CODE,BUSINESS_TYPE_NAME,ARREARS,TAX_POINT,ACCRUED_BALANCE,APPROVAL_COMP_DATE,CORPORATE_NAME,ENTRY_NAME,DEPARTMENT_NAME,CONTRACT_NAME,TERMS_CUSTOMER_NAME,LATEST_PAYMENT_MONTH,SALES_DEPARTMENT_CODE,NAME_OF_SALES_DEPART,SALES_MANAGER_CODE,NAME_OF_SALES_MANAGER,SALES_MANAGER_CONTACT_NBR,PRODUCT_LINE_CODING,PRODUCT_LINE_NAME,TERMS_CUSTOMER_CODE,RELATED_PARTIES,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [36]
            },
            # ict计提明细
            'DWD_M_ACC_HZ_ICT_PROVISION': {
                'tablename': 'dwd_m_acc_p_al_bd_ict_prvs',
                'base': self.dblink,
                'columns': 'USER_PROVINCE,USER_CITY,STATISTICAL_MONTH,BILLING_MONTH,ITEM_CODE,PROJECT_MANAGER,CONTRACT_NO,CLAUSE_NO,BUSINESS_TYPE_CODE,BUSINESS_TYPE_NAME,ARREARS,TAX_POINT,ACCRUED_BALANCE,CURRENT_ACCRUED_EXPENSES,APPROVAL_COMPLETION_DATE,CORPORATE_NAME,ENTRY_NAME,DEPARTMENT_NAME,CONTRACT_NAME,TERMS_CUSTOMER_NAME,LATEST_PAYMENT_MONTH,SALES_DEPARTMENT_CODE,NAME_OF_SALES_DEPARTMENT,SALES_MANAGER_CODE,NAME_OF_SALES_MANAGER,SALES_MANAGER_CONTACT_NBR,PRODUCT_LINE_CODING,PRODUCT_LINE_NAME,TERMS_CUSTOMER_CODE,RELATED_PARTIES,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [35, 38]
            },
            # ict核销明细
            'DWD_M_ACC_HZ_ICT_WOFF': {
                'tablename': 'dwd_m_acc_p_al_bd_ict_woff',
                'base': self.dblink,
                'columns': 'VERIFICATION_MONTH,USER_PROVINCE,USER_CITY,WRITE_OFF_SERIAL_NUMBER,ITEM_CODE,DEPARTMENT_CODE,PROJECT_MANAGER,PERSONNEL_NUMBER,CONTRACT_NO,CLAUSE_NO,BUSINESS_TYPE_CODE,BALANCE_OF_ARREARS,TAX_POINT,DOCUMENT_NUMBER,APPROVAL_COMPLETION_DATE,BILLING_MONTH,BUSINESS_TYPE_NAME,CORPORATE_NAME,ENTRY_NAME,DEPARTMENT_NAME,CONTRACT_NAME,TERMS_CUSTOMER_NAME,LATEST_PAYMENT_MONTH,SALES_DEPARTMENT_CODE,NAME_OF_SALES_DEPARTMENT,SALES_MANAGER_CODE,NAME_OF_SALES_MANAGER,SALES_MANAGER_CONTACT_NUMBER,PRODUCT_LINE_CODING,PRODUCT_LINE_NAME,TERMS_CUSTOMER_CODE,RELATED_PARTIES,ACCRUED_BALANCE,WRITE_OFF_INITIATING_EXPENSES,WRITE_OFF_ACTUAL_EXPENSES,VERIFICATION_TIME,OPERATOR,AUDIT_TIME,AUDITOR,RESERVED_FIELD_1,RESERVED_FIELD_2,KEEP_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [46]
            },
            # ict核销回收明细
            'DWD_M_ACC_HZ_ICT_WOFRECOVERY': {
                'tablename': 'dwd_m_acc_p_al_bd_ict_woff_rc',
                'base': self.dblink,
                'columns': 'RECYCLING_MONTH,USER_PROVINCE,USER_CITY,WRITE_OFF_SERIAL_NUMBER,ITEM_CODE,DEPARTMENT_CODE,PROJECT_MANAGER,PERSONNEL_NUMBER,CONTRACT_NO,CLAUSE_NO,BUSINESS_TYPE_CODE,AMOUNT_RECOVERED,TAX_POINT,DOCUMENT_NUMBER,APPROVAL_COMPLETION_DATE,BILLING_MONTH,BUSINESS_TYPE_NAME,WRITE_OFF_RECOVERY_NO,WRITE_OFF_RECOVERY_DATE,CORPORATE_NAME,ENTRY_NAME,DEPARTMENT_NAME,CONTRACT_NAME,TERMS_CUSTOMER_NAME,LATEST_PAYMENT_MONTH,SALES_DEPARTMENT_CODE,NAME_OF_SALES_DEPARTMENT,SALES_MANAGER_CODE,NAME_OF_SALES_MANAGER,PRODUCT_LINE_NAME,PRODUCT_LINE_CODING,PRODUCT_LINE_NAME_2,TERMS_CUSTOMER_CODE,RELATED_PARTIES,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [41]
            },
            # 2022年渠道口径通服欠费
            'DWD_M_ACC_HZ_GES_CHL_OWE': {
                'tablename': 't_public_owe_detail',
                'base': self.dblink,
                # 'columns': 'SOURCE,EPARCHY_NAME,STAT_MONTH,CYCLE_ID,SERIAL_NUMBER,CUST_TYPE,GROUP_TYPE,NET_TYPE,INTEGRATE_ITEM_CODE,DEVELOP_DEPART_ID,DEVELOP_DEPART_NAME,BILL_FEE,DEBT_FEE,CUST_NAME,CITY_NAME,USER_ID,ACCT_ID,CUST_ID,CITY_CODE,OPEN_DEPART_ID,BRAND_CODE,PRODUCT_ID,INITIAL_NET_TYPE,EPARCHY_CODE,PAY_CYCLE,REMOVE_TAG,DEVELOP_STAFF_NAME,DEVELOP_STAFF_PHONE,CHNL_TYPE,CHNL_TYPE_2022,SERVICE_KIND,RESERVE1,RESERVE2,RESERVE3,RESERVE4,MONTH_ID,PROV_ID',
                'columns': '账单来源,地市,计提月份,账单月份,用户号码,客户分类,用户属性,用户网别,账目编码,发展渠道编码,发展渠道名称,欠费余额,坏账准备计提余额,客户名称,区县名称,用户标识,账户标识,客户标识,归属区县,开户渠道,品牌编码,产品编码,原始用户网别,地市编码,缴费周期,注销标记,发展人姓名,手机号,渠道类型,渠道类型2022,业务类型,保留字段1,保留字段2,保留字段3,保留字段4,月账期,省分',
                'split_word': '|',
                'append': True,
                'filter_cols': [38],
                'special': 14,
                # 'column_cnt': 38
            },
            # 通服2022年渠道口径出账计收收入
            'DWD_M_ACC_HZ_GES_CHL_INCOME': {
                'tablename': 'dwd_m_acc_hz_ges_chl_income',
                'base': self.dblink,
                'columns': 'STAT_MONTH, PROVINCE_ID, EPARCHY_CODE, USER_ID, CUST_ID, NET_TYPE, INCOME_FEE, CHNL_TYPE, CUST_TYPE, GROUP_TYPE, CHNL_TYPE_2022, SERVICE_KIND, MONTH_ID, PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [15]
            },
            # 通服2022年渠道口径核销明细表
            'DWD_M_ACC_HZ_GES_CHL_WOFF': {
                'tablename': 'dwd_m_acc_hz_ges_chl_woff',
                'base': self.dblink,
                'columns': 'SOURCE, EPARCHY_NAME, BUSI_MONTH, CYCLE_ID, SERIAL_NUMBER, CUST_TYPE, GROUP_TYPE, NET_TYPE, INTEGRATE_ITEM_CODE, BILL_FEE, CACEL_SERIAL, CANCEL_FEE, REAL_CANCEL_FEE, INDB_TIME, OPER_CODE, AUDIT_CODE, AUDIT_FLAG, USER_ID, ACCT_ID, CUST_ID, CITY_CODE, CITY_NAME, DEVELOP_DEPART_ID, DEVELOP_DEPART_NAME, DEVELOP_STAFF_NAME, NUMBER_ID, CUST_NAME, CHNL_TYPE, CHNL_TYPE_2022, SERVICE_KIND, RESERVE1, RESERVE2, RESERVE3, RESERVE4, AREA_ID, MONTH_ID, PROV_ID',
                'split_word': '|',
                'append': True,
                'filter_cols': [38]
            }
        }

        # 数据迁入gabse配置
        self.move_gbase_confs = [
            {"current": "dwd_m_acc_p_al_bd_cb_owe", "history": "dwd_m_acc_p_al_bd_cb_owe_his"},
            {"current": "dwd_m_acc_p_al_bd_cb_prvs", "history": "dwd_m_acc_p_al_bd_cb_prvs_his"},
            {"current": "dwd_m_acc_p_al_bd_cb_woff_rc", "history": "dwd_m_acc_p_al_bd_cb_woff_rch"},
            {"current": "dwd_m_acc_p_al_bd_ict_owe", "history": "dwd_m_acc_p_al_bd_ict_owe_his"},
            {"current": "dwd_m_acc_p_al_bd_ict_prvs", "history": "dwd_m_acc_p_al_bd_ict_prvs_his"},
            {"current": "t_public_owe_detail", "history": "t_public_owe_detail_his"},
            {"current": "dwd_m_acc_hz_ges_chl_income", "history": "dwd_m_acc_hz_ges_chl_income_h"},
            {"current": "dwd_m_acc_p_al_bd_cb_woff", "history": "dwd_m_acc_p_al_bd_cb_woff_his"},
            {"current": "dwd_m_acc_hz_ges_chl_woff", "history": "dwd_m_acc_hz_ges_chl_woff_h"},
            {"current": "dwd_m_acc_p_al_bd_ict_woff", "history": "dwd_m_acc_p_al_bd_ict_woff_his"},
            {"current": "dwd_m_acc_p_al_bd_ict_woff_rc", "history": "dwd_m_acc_p_al_bd_ict_woff_rch"},
        ]

    def start(self):
        # 远程主机取本账期已经下发的文件
        logger.info("从远程主机下载接口文件。")
        self.get_file()

        # 文件入库
        logger.info("接口文件入库。")
        self.data_indb()

        # 统计入库的数据
        if self.deal_bool:
            logger.info("统计本月入库情况。")
            self.data_count()
        else:
            logger.info("不存在新的接口文件。")
            raise Exception("本次没有处理文件，不发送统计邮件！")
    
    def clear_tab(self):
        # 先将数据迁移到gbase库历史表
        self.move_gbase()
        # 清空当前表数据
        db = DbOperators(self.dblink, SerializeFactory.create_serialize(self.sql_xml))
        db.execute_series("clear_tab")
    
    def get_file(self):
        """从远程主机获取接口文件
        """
        if not os.path.exists(self.local_dir):
            os.mkdir(self.local_dir)
            self.clear_tab()
    
        ftp = FtpTool(**self.host_info)

        logger.info("主机连接成功！")

        pattern = re.compile(self.getfile_re)

        # 从远程接口目录获取文件并进行下载新账期的文件
        filelist = ftp.get_files_from_remotedir(self.remote_dir)
        for filename in filelist[self.remote_dir]:
            result = pattern.match(filename.upper())
            # 匹配成功进行下载
            if result:
                local_file = os.path.join(self.local_dir, filename)
                remote_file = os.path.join(self.remote_dir, filename)
                # 如果本地已经下载过了就不再下载了
                if not os.path.exists(local_file):
                    logger.info(f"下载文件{filename}")
                    ftp.download_file(local_file, remote_file)

    def data_indb(self):
        """文件入库
        """
        filelist = os.listdir(self.local_dir)
        # 只处理gz文件
        for filename in filelist:
            if filename[-3:] == '.gz':
                result = re.search(self.dealfile_re, filename)
                if not result:
                    logger.error(f"{filename}文件命名格式未知!")
                    continue

                # (dwd_m_acc_p_al_bd_cb_provision)_202202_076_000018_0.gz
                filetype = result.group(1)

                # (dwd_m_acc_p_al_bd_cb_provision_202202_076_000018_0).gz
                filehead = filename[0:-3]

                # 检查文件是否处理过
                deal_file = os.path.join(self.local_dir, f'{filehead}.deal')
                if os.path.exists(deal_file):
                    logger.info(f"{filename}已经执行过入库操作!")
                    continue

                # 检查chk文件是否存在
                # dwd_m_acc_p_al_bd_cb_provision_202202_076_000018_0.gz.1002728_63995473.chk
                # 1002728_63995473 前面是文件条数，后面是文件大小
                # chkPattern = f'{fileName}.(.*)_(.*).chk'
                chk_pattern = f'{filename}{self.chkfile_re}'
                chk_bool = False
                for chk_file in filelist:
                    result = re.search(chk_pattern, chk_file)

                    if result:
                        chk_bool = True
                        break

                # chk文件存在再进行处理
                if not chk_bool:
                    logger.info(f"{filename}不存在chk文件，删除文件重新下载!")
                    os.remove(os.path.join(self.local_dir, filename))
                    continue

                # 检查文件入库规则是否配置
                indb_ini = self.datatype.get(filetype.upper())
                if not indb_ini:
                    logger.error(f"{filename}未配置入库规则!")
                    continue

                # 解压
                in_file = os.path.join(self.local_dir, filename)
                out_file = os.path.join(self.local_dir, filehead)
                gunzip_file(in_file, out_file)

                # 入库
                indb_ini.update({'filename': out_file})
                if LoadIn.in_by_txt(**indb_ini) > 0:
                    self.deal_bool = True

                # 生成已处理文件，并删除解压的文件
                os.mknod(deal_file)
                os.remove(out_file)

                logger.info(f"{filename}入库成功!")

    def data_count(self):
        """统计本月入库情况
        """
        # 防止数据库连接超时，重新创建数据库连接
        db = DbOperators(self.dblink, SerializeFactory.create_serialize(self.sql_xml))
        db.execute_series("count_result")

    def move_gbase(self):
        """将当前表数据迁入gbase
        """
        logger.info("数据迁移到gbase")
        for conf in self.move_gbase_confs:
            table_current = conf.get("current")
            table_history = conf.get("history")

            filename = os.path.join(SQL_LOAD_OUT_PATH, f"{table_current}_mvgbase.dat")

            # 使用oracle工具orato8a导出数据，效率较高
            o2c = OracleReader2CsvWriter(self.dblink, table_current, filename, split_word="#&")
            export_num = o2c.write()

            if export_num == 0:
                os.remove(filename)
                continue

            # 将文件数据导入gbase
            writer = GbaseWriter(self.dblink_history, table_history, filename)
            import_num = writer.write()
            
            if import_num != export_num:
                raise Exception(f"表{table_current}数据迁入gbase异常！")
            
            logger.info(f"表{table_current}数据迁移完毕，迁移数据量{import_num}")

            # 删除临时文件
            os.remove(filename)