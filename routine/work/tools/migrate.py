import enum
import os
import sys
import cx_Oracle

# 添加项目路径，即当前文件所在目录的上一级目录
MODULE_PATH = os.path.abspath(os.path.join(os.path.split(os.path.realpath(__file__))[0], '..', '..', '..'))
sys.path.append(MODULE_PATH)

from routine.conf.settings import EBase, DATA_BASE_CONF, SQL_LOAD_OUT_PATH
from routine.common.utils.public import DATE_CONST
from routine.common.utils.datax import GbaseWriter, DbReader, DbWriter, CsvWriter, OracleReader2CsvWriter, CsvReader


class ConvertType(enum.Enum):
    Oracle2Gbase = 0
    Gbase2Oracle = 1

# 本地数据库，卡夫卡hwbilling用户
local_base = EBase.HWBILLING_KAFKAACT

# 目前只能手工建表
def get_type_map(desc: list, convert: ConvertType) -> str:
    """数据类型转换

    Args:
        desc (list): 需要转换的类型信息
        convert (TypeMap): 映射类型

    Returns:
        str: 转换后的类型
    """
    type_map_all = {
        ConvertType.Oracle2Gbase:
        {
            cx_Oracle.NUMBER: "bigint",
            cx_Oracle.STRING: "varchar",
            cx_Oracle.DATETIME: "datetime",
        },
        ConvertType.Gbase2Oracle:
        {
            8: "number", 
            246: "number",
            253: "varchar2(2000)",
            12: "date",
        }
    }

    type_map = type_map_all.get(convert)

    old_type = desc[1]
    new_type = type_map.get(old_type)

    if old_type == cx_Oracle.NUMBER and desc[5] > 0:
        new_type = f"decimal({desc[4]},{desc[5]})"
    elif old_type == cx_Oracle.NUMBER and desc[5] < 0:
        new_type = "varchar(20)"
    elif old_type == cx_Oracle.STRING:
        new_type = f"{new_type}({desc[2]})"
    
    return new_type

def get_create_sql(description: list, convert: ConvertType) -> str:
    col_str_list = []
    for des in description:
        col_name = str(des[0], encoding="utf-8").lower() if isinstance(des[0], bytes) else des[0].lower()
        col_type = get_type_map(des, convert)
        col_str = f"{col_name} {col_type}"
        col_str_list.append(col_str)
    
    sql = ','.join(col_str_list)

    return sql

def migrate_data(command: str, basename: str, tablename: str, sql: str=None):
    if command not in ("push", "pull"):
        print(f"{DATE_CONST.now_format} 只支持push pull命令，输入命令错误：{command}")
        return

    # 远程数据库
    if basename == "gbase67":
        remote_base = EBase.QUERY_GBASE
    elif basename == "gbase73":
        remote_base = EBase.QUERY_GBASE_73
    elif basename == "income":
        remote_base = EBase.INCOME_MYSQL
    else:
        print(f"{DATE_CONST.now_format} 暂不支持的数据库：{basename}")
        return

    if sql is None:
        sql = f"select * from {tablename}"

    # 从远程数据库拉数据
    if command == "pull":
        print(f"{DATE_CONST.now_format} 开始从远程数据库{basename}拉取数据，表:{tablename}，sql:{sql}")
        deal_num = pull(remote_base, tablename, sql)

    # 向远程数据库推送数据
    if command == "push":
        print(f"{DATE_CONST.now_format} 开始向远程数据库{basename}推送数据，表:{tablename}，sql:{sql}")
        deal_num = push(remote_base, tablename, sql)

    print(f"{DATE_CONST.now_format} 数据迁移完毕，共计迁移数据{deal_num}条。")

def pull(base: EBase, tablename: str, sql: str) -> int:
    """从远程数据库拉取数据到本地

    Args:
        base (EBase): 数据库连接
        tablename (str): 数据库表
        sql (str): sql语句

    Returns:
        int: 处理条数
    """
    reader = DbReader(base=base, sql=sql)
    writer = DbWriter(base=local_base, tablename=tablename)
    deal_num = writer.write(reader.read())
    return deal_num

def push(base: EBase, tablename: str, sql: str) -> int:
    """将数据推送到远程数据库

    Args:
        base (EBase): 数据库连接
        tablename (str): 数据库表
        sql (str, optional): sql语句

    Returns:
        int: 处理条数
    """
    if DATA_BASE_CONF[base].get("type", "oracle") == "gbase":
        filename = os.path.join(SQL_LOAD_OUT_PATH, f"{tablename}-{DATE_CONST.now}.dat")
        o2c = OracleReader2CsvWriter(base=local_base, tablename=tablename, filename=filename, sql=sql, split_word="#&")
        o2c.write()
        writer = GbaseWriter(base=base, tablename=tablename, filename=filename)
        deal_num = writer.write()
    else:
        reader = DbReader(base=local_base, sql=sql)
        writer = DbWriter(base=base, tablename=tablename)
        deal_num = writer.write(reader.read())
    return deal_num

if __name__ == "__main__":
    if len(sys.argv) < 4 or len(sys.argv) > 5:
        print("USAGE: work pull|push 远程数据库 表名 [sql]")
        exit(1)
    
    command, basename, tablename = sys.argv[1:4]
    sql = None
    if len(sys.argv) == 5:
        sql = sys.argv[4]

    migrate_data(command=command, basename=basename, tablename=tablename, sql=sql)
    

