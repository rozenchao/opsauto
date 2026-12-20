import itertools
import os
from time import sleep

from routine.common.logger import logger
from routine.common.office import ExcelFactory
from routine.common.database import DatabaseFactory, EBase
from routine.conf.settings import DATA_BASE_CONF, SQL_LOAD_OUT_PATH
from routine.common.utils.datax import CsvReader, CsvWriter, GbaseWriter, DbWriter, DbReader


# 系统默认编码是gbk，修改为utf-8
os.environ['NLS_LANG'] = 'SIMPLIFIED CHINESE_CHINA.UTF8'


class LoadOut:
    '''导出功能'''
    @staticmethod
    def out_by_excel(filename: str, 
                     sql: str, 
                     sheet_index: int=0, 
                     sheet_name: str="", 
                     base: EBase=EBase.WORK_WK_KAFKAACT,
                     headers: bool=False,
                     template: str=None,
                     cell: str=None) -> int:
        """将sql语句执行结果导出成excel

        Args:
            filename (str): 文件名称(含路径)
            sql (str): 导出语句
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            sheet_name (str, optional): sheet页名称，为空时自动按"Sheet+索引"命名. Defaults to ''.
            db (EBase, optional): 数据库. Defaults to EBase.WORK_WK_KAFKAACT.
            headers (bool, optional): 数据导出添加sql列名. Defaults to False.
            template (str, optional): excel模板(含路径). Defaults to None.
            cell (str, optional): 起始单元格. Defaults to None.
        
        Return:
            int: 返回导出的行数
        """
        if not sql:
            raise Exception('未提供导出语句！')

        if not filename:
            raise Exception('未提供文件名称！')

        # 查询数据
        db = DatabaseFactory.create_connect(base)
        data_list = db.select(sql, headers=headers)

        # 生成excel
        if template:
            open_file = template
        else:
            open_file = filename

        xlsx = ExcelFactory.create_excel(open_file)

        # sheet页索引比现有sheet页索引大，自动添加新sheet页
        if sheet_index > len(xlsx.sheets) - 1:
            xlsx.add_sheet(sheet_name)
        elif sheet_name:
            xlsx.modify_sheet_name(sheet_index, sheet_name)

        # 写数据
        if cell:
            xlsx.write_by_cell(sheet_index, cell, data_list)
        else:
            xlsx.write_by_row(sheet_index, data_list)

        # 保存文件
        xlsx.save(filename)

        return len(data_list)

    @staticmethod
    def out_by_txt(filename: str,
                   sql: str,
                   base: EBase=EBase.WORK_WK_KAFKAACT,
                   *,
                   params: list=[],
                   split_string: str=',',
                   headers: bool=False,
                   every_size: int=10000,
                   quote: bool=False) -> int:
        """将数据导出到文本

        Args:
            filename (str): 文件名称(含路径)
            sql (str): sql语句
            base (EBase, optional): 数据库. Defaults to EBase.WORK_WK_KAFKAACT.
            params (list, optional): sql绑定变量. Defaults to [].
            split_string (str, optional): 分隔符. Defaults to ','.
            header (bool, optional): 是否包含表头. Defaults to False.
            every_size (int, optional): 每次从游标中读取条数. Defaults to 10000.
            quote (bool, optional): 是否添加双引号. Defaults to False.

        Returns:
            int: 返回导出的行数
        """

        if not filename:
            raise Exception('未提供文件名称！')
        
        if not sql:
            raise Exception('未提供导出语句！')
        
        # 创建reader
        db_reader = DbReader(base=base, sql=sql, params=params, headers=headers, linesize=every_size)

        # 创建writer
        csv_writer = CsvWriter(filename=filename, split_word=split_string, quote=quote)

        # 导出数据
        deal_num = csv_writer.write(db_reader.read())

        return deal_num
        
        # # 查询数据
        # db = DatabaseFactory.create_connect(base)
        # data_generator = db.select_generator(sql, headers=headers, linesize=every_size)

        # with open(filename, 'w') as f:
        #     for datas in data_generator:
        #         # join只能拼接str，先将所有字段全部转换成str
        #         if split_string == ',' and quote is True:
        #             f.writelines('\n'.join(
        #                 [split_string.join([str(f'"{_}"' if _ is not None else '""') for _ in d]) for d in datas]))
        #         else:
        #             f.writelines('\n'.join(
        #                 [split_string.join([str(_ if _ is not None else '') for _ in d]) for d in datas]))
        #         f.write('\n')
        #         f.flush()
                

class LoadIn:
    """导入功能
    """
    @staticmethod
    def in_by_excel(tablename: str, filename: str, sheet_index: int=0, base: EBase=EBase.WORK_WK_KAFKAACT, columns: str=None, linesize: int=0) -> int:
        """将excel文件内容导入到数据库中

        Args:
            tablename (str): 数据库表名
            filename (str): 导入文件(含路径)
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            base (EBase, optional): 数据库. Defaults to EBase.WORK_WK_KAFKAACT.
            columns (str, optional): 需要导入的数据库表列，以逗号隔开。默认为空，为空时表示数据库表所有列. Defaults to None.
            linesize (int, optional): 每次导入的条数，如果为0，则一次性导入. Defaults to 0.
        Return:
            int: 返回导入的行数
        """
        # 读取excel数据
        logger.info(f'加载excel{filename!r}...')
        xlsx = ExcelFactory.create_excel(filename)
        logger.info(f'读取{xlsx.sheetnames[sheet_index]!r}sheet页数据')
        data_list = xlsx.read_sheet(sheet_index)

        if not data_list:
            return 0
        
        # 拼装导入sql
        logger.info('拼装sql...')

        sql = f'insert into {tablename}'
        sql += f'({columns}) values(' if columns else ' values('

        # gbase数据入库时，insert语句绑定变量是 %s,%s,%s 的格式
        if DATA_BASE_CONF[base].get("type", "oracle") != "gbase":
            sql += ','.join([f':v{index}' for index, _ in enumerate(data_list[0])]) + ')'
        else:
            sql += ','.join(['%s' for _ in enumerate(data_list[0])]) + ')'

        logger.info(f'sql语句：{sql}')
        logger.info('开始数据导入...')
        db = DatabaseFactory.create_connect(base)

        if linesize > 0:
            all_size = len(data_list)
            step = linesize
            start = 0
            end = step
            while all_size > start:
                db.executemany(sql, data_list[start:end])
                logger.info(f"导入{len(data_list[start:end])}条...")
                start = end
                end += step
        else:
            db.executemany(sql, data_list)
        logger.info(f'数据导入完毕，共计导入{len(data_list)}条')

        return len(data_list)

    @staticmethod
    def in_by_txt(filename: str,
                  tablename: str,
                  base: EBase=EBase.WORK_WK_KAFKAACT,
                  columns: str=None,
                  split_word: str=',',
                  append: bool=True,
                  filter_cols: list=[],
                  encoding: str='utf-8',
                  readline: int=10000,
                  special: int=0) -> int:
        """将数据文件导入数据库

        Args:
            filename (str): 导入的文件(含路径)
            tablename (str): 数据库表
            base (EBase): 数据库
            columns (str, optional): 表列名，格式col1,col2,col3. Defaults to ''.
            split_word (str, optional): 数据分隔符. Defaults to ','.
            append (bool, optional): 是否向表中追加数据，False时会先清空表. Defaults to True.
            filter_cols (list, optional): 文件中要过滤的数据，即不导入表的数据，格式[1,6,10]. Defaults to [].
            encoding (str, optional): 文件编码. Defaults to 'utf-8'.
            readline (int, optional): 单次处理行数. Defaults to 10000.
            specials (list, optional): 特殊处理列，值包含分隔符时，会做特殊处理，目前只能处理值中有一个分隔符的情况. Defaults to [].

        Returns:
            int: 导入条数
        """
        # 创建reader
        csv_reader = CsvReader(filename=filename, split_word=split_word, encoding=encoding, readline=readline)

        # gbase使用gccli方式进行导入，其他数据库还使用insert方式
        if DATA_BASE_CONF[base].get("type", "oracle") == "gbase":
            # 先将数据写入csv
            csv_file = os.path.join(SQL_LOAD_OUT_PATH, os.path.basename(filename))
            csv_writer = CsvWriter(csv_file, split_word="#&")
            csv_writer.write(csv_reader.read(filter_cols=filter_cols, special=special))

            # 从csv导入到gbase
            gbase_writer = GbaseWriter(base=base, tablename=tablename, filename=csv_file, columns=columns, append=append)
            deal_num = gbase_writer.write()

            # 删除中间文件
            os.remove(csv_file)
        else:
            # 创建writer并写入数据
            db_write = DbWriter(base=base, tablename=tablename, columns=columns, append=append)
            deal_num = db_write.write(csv_reader.read(filter_cols=filter_cols, special=special))

        return deal_num

        # db = DatabaseFactory.create_connect(base)

        # if not append:
        #     db.execute(f'truncate table {tablename}')
        
        # with open(filename, 'r', encoding=encoding) as f:
        #     # 记录成功入库条数
        #     indb_line = 0
        #     # 文件列数
        #     column_cnt_chk = 0

        #     while True:
        #         # 每次处理realline行
        #         every_list = list(itertools.islice(f, 0, readline))

        #         if not every_list:
        #             break
            
        #         # 有些行的数据列中可以存在分隔符，以文件首行确定数据的列数
        #         # 根据传入的列数据或文件第一行记录列数
        #         if not column_cnt_chk:
        #             column_cnt_chk = len(every_list[0].strip('\n').split(split_word)) if column_cnt == -1 else column_cnt
        #             logger.info(f'文件{filename!r}列数{column_cnt_chk}')

        #         indb_line = indb_line + len(every_list)

        #         # 将数据转换成数组
        #         data_list = []
        #         for index, row in enumerate(every_list):
        #             tmp_data = row.strip('\n').split(split_word)

        #             # 如果数据中存在分隔符，对数据进行合并处理
        #             # 目前没有想到好的方便的办法，先以文件的第一行列数为准来判断是否需要合并，如果第一行数据就有问题就芭比Q了
        #             row_data = []
        #             if specials and len(tmp_data) > column_cnt_chk:
        #                 # logger.info(f'合并前数据{tmp_data}')
        #                 special_bool = False
        #                 for _index, _value in enumerate(tmp_data):
        #                     tmp_value = _value

        #                     if not special_bool:
        #                         for col_num in specials:
        #                             # 把需要合并的列与前一列合并
        #                             if col_num == _index:
        #                                 special_bool = True
        #                                 break

        #                     if special_bool:
        #                         col_value = row_data[-1] + split_word + tmp_value
        #                         row_data[-1] = col_value
        #                         special_bool = False
        #                     else:
        #                         col_value = tmp_value
        #                         row_data.append(col_value)
        #             else:
        #                 row_data = tmp_data

        #             # 过滤数据，不需要导入到数据库中的列过滤掉
        #             if filter_cols:
        #                 new_data = []
        #                 last = 0
        #                 for index, filter in enumerate(filter_cols):
        #                     if filter < 1 or filter > len(row_data):
        #                         raise Exception('过滤列数非法!')

        #                     if filter < last:
        #                         raise Exception('过滤列数请按从小到大排列!')

        #                     start = 0 if index == 0 else last
        #                     end = filter-1
        #                     new_data.extend(row_data[start:end])
        #                     last = filter

        #                 if filter_cols[-1] < len(row_data):
        #                     new_data.extend(row_data[last:])

        #             else:
        #                 new_data = row_data

        #             data_list.append(new_data)

        #         # 检查一下数据列和表列数量
        #         if columns:
        #             column_list = columns.split(',')
        #             if len(column_list) != len(data_list[0]):
        #                 raise Exception('数据列与表列数量不符,请核实!')

        #             # 拼装sql
        #             sql = f'''insert into {tablename}({columns}) values('''
        #         else:
        #             # 拼装sql
        #             sql = f'''insert into {tablename} values('''

        #         # gbase数据入库时，insert语句绑定变量是 %s,%s,%s 的格式
        #         if DATA_BASE_CONF[base].get("type", "oracle") != "gbase":
        #             sql += ','.join([f':v{index}' for index, _ in enumerate(data_list[0])]) + ')'
        #         else:
        #             sql += ','.join(['%s' for _ in enumerate(data_list[0])]) + ')'

        #             # gbase数据库lock有释放慢的问题，每次执行sleep一下
        #             sleep(0.5)

        #         # 数据入表
        #         try:
        #             db.executemany(sql, data_list)
        #         except Exception as e:
        #             raise e

        #     return indb_line


if __name__ == '__main__':
    # LoadIn.in_by_excel('zrz_test_20230906',filename=r'D:\work\c-日常需求\001-数据提取修复\z-20230821欠费强开用户\2023年全省欠费强制开机用户明细数据6-8\2023年全省欠费强制开机用户明细数据6-8.xlsx', sheet_index=1, base=EBase.HWBILLING_KAFKAACT)
    params = {
        "filename": r"D:\workspace\python\work_gbase\routine\file\data\DWD_M_ACC_HZ_CB_OWE_202309_1_076_035_034_035_034_035_034",
        "tablename": "query.dwd_m_acc_p_al_bd_cb_owe",
        "base": EBase.QUERY_GBASE_73,
        "columns": "SOURCE_OF_BILL,EPARCHY_NAME,ACCRUAL_MONTH,BILLING_MONTH,USER_NUMBER,CUSTOMER_CLASSIFICATION,USER_ATTRIBUTE,USER_NETWORK,ACCOUNT_CODE,DEVELOPMENT_CHANNEL_CODING,DEVELOPMENT_CHANNEL_NAME,ARREARS,ACCRUED_EXPENSES,CUSTOMER_NAME,NAME_OF_DISTRICT_AND_COUNTY,USER_ID,ACCOUNT_IDENTIFICATION,CUSTOMER_IDENTIFICATION,BELONGING_CITY_CODE,ACCOUNT_OPENING_CHANNEL,BRAND_CODE,PRODUCT_CODE,ORIGINAL_USER_NETWORK,CITY_CODE,PAYMENT_CYCLE,SIGN_OFF,NAME_OF_DEVELOPER,CELL_PHONE_NUMBER,CHANNEL_TYPE,RESERVED_FIELD_1,RESERVED_FIELD_2,RESERVED_FIELD_3,RESERVED_FIELD_4,MONTH_ID,PROV_ID",
        'split_word': '|',
        'append': True,
        'filter_cols': [36],
        "readline":10000
    }
    cnt = LoadIn.in_by_txt(**params)
    logger.info(f'导入{cnt}条！')

    # LoadOut.out_by_txt(r"D:\workspace\python\work_gbase\routine\file\data\test.txt",
    #                    "select user_id, eparchy_code from ucr_crm5.tf_f_user where rownum < 200001",
    #                    quote=True)