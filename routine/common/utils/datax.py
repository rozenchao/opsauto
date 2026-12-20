import csv
import itertools
import os
import re
import subprocess
from time import sleep
from typing import Generator
from routine.common.database import DatabaseFactory, EBase
from routine.common.logger import logger
from routine.conf.settings import HOST_INFO, DATA_BASE_CONF, SQL_LOAD_OUT_PATH, GCCLI_USE_PATH
from routine.common.utils.public import DATE_CONST, check_command_exists
from routine.common.ssh import SSH
from routine.common.sftp import FtpTool


class CsvReader:
    """从csv格式的文件中读取数据，以Generator形式返回数据
    """
    def __init__(self, filename: str, *, split_word: str=',', encoding: str='utf-8', readline: int=10000) -> None:
        self.filename = filename
        self.split_word = split_word
        self.encoding = encoding
        self.readline = readline

    def read(self, *, filter_cols: list=[], special: int=0) -> Generator:
        """读取csv数据，以Generator形式返回数据

        Args:
            filter_cols (list, optional): 文件中要过滤的列，列从1开始。格式[1,6,10]. Defaults to [].
            special (int, optional): 特殊处理列，列从1开始，值包含分隔符时，会做特殊处理，目前只能一个列有问题且值中有一个分隔符的情况. Defaults to 0.
        """
        with open(self.filename, 'r', encoding=self.encoding) as f:
            # 记录数据列数
            column_num = 0

            while True:
                lines = list(itertools.islice(f, 0, self.readline))

                if not lines:
                    break
                
                # 获取文件第一行数据的列数，特殊处理列时使用。
                if not column_num:
                    column_num = len(lines[0].strip('\n').split(self.split_word))
                
                # 解析数据
                datas = []
                for row in lines:
                    row_data = row.strip('\n').split(self.split_word)

                    # 处理列中有分隔符的情况
                    if special > 0 and len(row_data) > column_num:
                        row_data[special-1] = row_data[special-1] + self.split_word + row_data[special]
                        row_data.pop(special)

                    # 过滤列
                    if filter_cols:
                        filter_cols.sort(reverse=True)
                        [row_data.pop(col_num-1) for col_num in filter_cols]    

                    datas.append(row_data)

                yield datas


# TODO: 更换成csv模块读取文件，且字段值可添加双引号（无双引号也不影响读取），后续考虑将CsvReader替换掉，主要是坏账数据入库现使用
class CsvReaderNew:
    def __init__(self, filename: str, *, split_word: str=',', encoding: str='utf-8', readline: int=10000) -> None:
        self.filename = filename
        self.split_word = split_word
        self.encoding = encoding
        self.readline = readline
        self.quotechar = '"'
    
    def read(self, *, filter_cols: list=[], special: int=0) -> Generator:
        """读取csv数据，以Generator形式返回数据

        Args:
            filter_cols (list, optional): 文件中要过滤的列，列从1开始。格式[1,6,10]. Defaults to [].
            special (int, optional): 特殊处理列，列从1开始，值包含分隔符时，会做特殊处理，目前只能一个列有问题且值中有一个分隔符的情况. Defaults to 0.
        """
        with open(self.filename, 'r', encoding=self.encoding) as f:
            # 记录数据列数
            column_num = 0

            while True:
                lines_tmp = list(itertools.islice(f, 0, self.readline))    
                # 修改为使用csv模块解析文件
                lines = csv.reader(lines_tmp, delimiter=self.split_word, quotechar=self.quotechar)
                
                # 迭代器不能使用这种方式判断是否为空，判断的时候会前移一步，丢失一条数据
                # if not any(lines):
                #     break
                
                # 解析数据
                datas = []
                for row in lines:
                    # row_data = row.strip('\n').split(self.split_word)
                    row_data = row

                    # 获取文件第一行数据的列数，特殊处理列时使用。
                    if not column_num:
                        column_num = len(row_data)

                    # 处理列中有分隔符的情况
                    if special > 0 and len(row_data) > column_num:
                        row_data[special-1] = row_data[special-1] + self.split_word + row_data[special]
                        row_data.pop(special)

                    # 过滤列
                    if filter_cols:
                        filter_cols.sort(reverse=True)
                        [row_data.pop(col_num-1) for col_num in filter_cols]    

                    datas.append(row_data)

                if not datas:
                    break
                
                yield datas


class DbReader:
    """使用select命令从数据库中读取数据，以Generator形式返回数据，效率较低
    """
    def __init__(self, base: EBase, sql: str, *, params: list=[], headers: bool=False, linesize: int=10000) -> None:
        self.base = base
        self.sql = sql
        self.params = params
        self.headers = headers
        # self.dict_form = dict_form
        self.linesize = linesize
        self.db = None
    
    def read(self) -> Generator:
        self.db = DatabaseFactory.create_connect(self.base)
        result = self.db.select_generator(self.sql, params=self.params, headers=self.headers, linesize=self.linesize)
        return result


class CsvWriter:
    """将reader工具读取的数据，输入到csv形式的文件，可自定义分隔符
    """
    def __init__(self, filename: str, *, split_word: str=",", quote: bool=False) -> None:
        self.filename = filename
        self.split_word = split_word
        self.quote = quote
    
    def write(self, generator: Generator) -> int:
        with open(self.filename, 'w') as f:
            deal_num = 0
            for datas in generator:
                # join只能拼接str，先将所有字段全部转换成str
                if self.quote is True:
                    f.writelines('\n'.join(
                        [self.split_word.join([str(f'"{_}"' if _ is not None else '""') for _ in d]) for d in datas]))
                else:
                    f.writelines('\n'.join(
                        [self.split_word.join([str(_ if _ is not None else '') for _ in d]) for d in datas]))
                f.write('\n')
                f.flush()
                deal_num += len(datas)
        return deal_num


class DbWriter:
    """将reader工具读取的数据导入数据库
    """
    def __init__(self, base: EBase, tablename: str, *, columns: str=None, append: bool=True) -> None:
        self.base = base
        self.tablename = tablename
        self.columns = columns
        self.append = append
    
    def write(self, generator: Generator) -> int:
        if self.columns:
            sql = f"insert into {self.tablename}({self.columns}) values("
        else:
            sql = f"insert into {self.tablename} values("

        db = DatabaseFactory.create_connect(self.base)
        
        deal_num = 0
        column_bool = True

        # 如果不是追加数据，则清空原表
        if not self.append:
            db.execute(f"truncate table {self.tablename}")

        for datas in generator:
            if column_bool:
                column_bool = False
                # gbase数据入库时，insert语句绑定变量是 %s,%s,%s 的格式
                if DATA_BASE_CONF[self.base].get("type", "oracle") == "gbase":
                    sql += ','.join(['%s' for _ in enumerate(datas[0])]) + ')'
                # mysql数据入库时，insert语句绑定变量是 ?,?,? 的格式
                elif DATA_BASE_CONF[self.base].get("type", "oracle") in ("oceanbase","mysql"):
                    sql += ','.join(['?' for _ in enumerate(datas[0])]) + ')'
                else:
                    sql += ','.join([f':v{index}' for index, _ in enumerate(datas[0])]) + ')'    
                    
            if DATA_BASE_CONF[self.base].get("type", "oracle") == "gbase":
                # gbase数据库lock有释放慢的问题，每次执行sleep一下
                sleep(0.5)

            deal_num += len(datas)

            # logger.debug(sql)
            db.executemany(sql, datas)
        
        return deal_num


class OracleReader2CsvWriter:
    """通过oracle工具orato8a将表数据导出到文件，需要安装orato8a
    """
    def __init__(self, base: EBase, tablename: str, filename: str, *, sql: str=None, split_word: str=",") -> None:
        self.base = DATA_BASE_CONF[base]
        self.tablename = tablename
        self.filename = filename
        self.split_word = split_word
        self.sql = sql
    
    def write(self):
        command = [
            f"{os.environ['ORACLE_HOME']}/lib/orato8a",
            f"--user={self.base['user']}/{self.base['password']}@{self.base['base']}",
            f"--file={self.filename}",
            f"--field={self.split_word}",
            "--format=3",
            "--parallel=10",
        ]

        if self.sql:
            command.append(f"--query={self.sql}")
        else:
            command.append(f"--table_name={self.tablename}")

        out = subprocess.run(command, check=True, stdout=subprocess.PIPE)

        result = re.search(r"export rows:\s(\d*)\s", out.stdout.decode())
        deal_num = int(result.group(1)) if result else 0

        return deal_num


class _GbaseWriterLocal:
    """使用gbase工具gccli将数据文件导入gbase数据库，需要安装gccli
    """
    def __init__(self, base:EBase, tablename: str, filename: str, *, split_word: str="#&", columns: str=None, append: bool=True) -> None:
        self.base = DATA_BASE_CONF[base]
        self.tablename = tablename
        self.filename = filename
        self.host = HOST_INFO["gbase"]
        self.split_word = split_word
        self.columns = columns
        self.append = append
    
    def write(self):
        # 非追加则先清空表
        if not self.append:
            db = DatabaseFactory.create_connect(self.base)
            db.execute(f"truncate table {self.tablename}")

        command = [
            "gccli",
            f"-D{self.base['db']}",
            f"-u{self.base['user']}",
            f"-p{self.base['password']}",
            f"-h{self.base['dsn']}",
            f"-P{self.base['port']}",
            "-vvv",
            # f"-eload data infile 'sftp://{self.host['username']}:{self.host['password']}@{self.host['hostname']}/{self.filename}' into table query.{self.tablename} data_format 3 fields terminated by '{self.split_word}' lines terminated by '\\n'"
        ]

        if self.columns:
            command.append(f"-eload data infile 'sftp://{self.host['username']}:{self.host['password']}@{self.host['hostname']}/{self.filename}' into table query.{self.tablename} data_format 3 fields terminated by '{self.split_word}' table_fields '{self.columns}'")
        else:
            command.append(f"-eload data infile 'sftp://{self.host['username']}:{self.host['password']}@{self.host['hostname']}/{self.filename}' into table query.{self.tablename} data_format 3 fields terminated by '{self.split_word}'") # lines terminated by '\\x02\\x03\\x04'

        out = subprocess.run(command, check=True, stdout=subprocess.PIPE)

        result = re.search(r"Loaded (\d*) records, Skipped (\d*) records", out.stdout.decode())
        if not result:
            return 0
        
        load_num = int(result.group(1))
        skip_num = int(result.group(2))

        if skip_num:
            logger.warning(f"请注意，有{skip_num}条数据未成功导入！")
        
        return load_num


class _GbaseWriterRemote:
    """使用gbase工具gccli将数据文件导入gbase数据库，需要安装gccli，在本机未安装gccli的情况下去32主机执行
    """
    def __init__(self, base:EBase, tablename: str, filename: str, *, split_word: str="#&", columns: str=None, append: bool=True) -> None:
        self.base = DATA_BASE_CONF[base]
        self.tablename = tablename
        self.filename = filename
        self.host = HOST_INFO["gbase@133.160.105.32"]
        self.split_word = split_word
        self.columns = columns
        self.append = append
    
    def write(self):
        # 非追加则先清空表
        if not self.append:
            db = DatabaseFactory.create_connect(self.base)
            db.execute(f"truncate table {self.tablename}")
        
        # 将文件上传到远程主机
        sftp = FtpTool(**self.host)
        remote_file = os.path.join(GCCLI_USE_PATH, os.path.basename(self.filename))
        sftp.upload_file(self.filename, remote_file)

        # gccli -Dquery -uwork_wk -pQuer66_GB -h133.160.105.67 -vvv  -e"load data infile 'sftp://gbase:Qamk_HN0@133.160.105.67/home/gbase/billing/user/zhaorz/pyshell/test/routine/file/data/write/tf_b_writeofflog_d_20241201.txt'  into table query.zrz_tf_b_writeofflog_20241201 data_format 3 fields terminated by '\\001' lines terminated by '\\002' "
        command = [
            "gccli",
            f"-D{self.base['db']}",
            f"-u{self.base['user']}",
            f"-p{self.base['password']}",
            f"-h{self.base['dsn']}",
            f"-P{self.base['port']}",
            "-vvv",
            # f"-eload data infile 'sftp://{self.host['username']}:{self.host['password']}@{self.host['hostname']}/{self.filename}' into table query.{self.tablename} data_format 3 fields terminated by '{self.split_word}' lines terminated by '\\n'"
        ]

        # 32主机使用sftp会报错
        if self.columns:
            command.append(f"""-e"load data infile 'ftp://{self.host['username']}:{self.host['password']}@{self.host['hostname']}/{remote_file}' into table query.{self.tablename} data_format 3 fields terminated by '{self.split_word}' table_fields '{self.columns}'" """)
        else:
            command.append(f"""-e"load data infile 'ftp://{self.host['username']}:{self.host['password']}@{self.host['hostname']}/{remote_file}' into table query.{self.tablename} data_format 3 fields terminated by '{self.split_word}'" """)   # lines terminated by '\\x02\\x03\\x04'

        command_remote = ' '.join(command)
        logger.debug(command_remote)
        ssh = SSH(**self.host)
        stdout, stderr = ssh.exec_command(f"source ~/.bash_profile; {command_remote}")

        if stderr:
            raise Exception(f"数据导出报错：{stderr}")
 
        result = re.search(r"Loaded (\d*) records, Skipped (\d*) records", stdout)
        if not result:
            return 0
        
        load_num = int(result.group(1))
        skip_num = int(result.group(2))

        if skip_num:
            logger.warning(f"请注意，有{skip_num}条数据未成功导入！")
        
        return load_num


GbaseWriter = _GbaseWriterLocal if check_command_exists("gccli") else _GbaseWriterRemote
    

class _GbaseReaderLocal:
    """使用工具gccli从gbase数据库导出数据生成文件，需要安装gccli
    """
    def __init__(self, base: EBase, sql: str, filename: str, *, split_word: str="#&") -> None:
        self.base = DATA_BASE_CONF[base]
        self.sql = sql
        self.filename = filename
        self.split_word = split_word
    
    def reader(self):
        # gccli -ucbs_4g -pcbsquery -Dquery -h133.160.105.21 -vvv -e "rmt:select * from query.zrz_tmp_011 into outfile '/home/gbase/billing/user/zhaorz/shell/zrz_tmp_011' FIELDS TERMINATED BY ','  WRITEMODE BY OVERWRITES NULL_VALUE ''";
        command = [
            "gccli",
            f"-D{self.base['db']}",
            f"-u{self.base['user']}",
            f"-p{self.base['password']}",
            f"-h{self.base['dsn']}",
            f"-P{self.base['port']}",
            "-vvv",
            "-e",
            f"rmt:{self.sql} into outfile '{self.filename}' FIELDS TERMINATED BY '{self.split_word}'  WRITEMODE BY OVERWRITES NULL_VALUE ''",
        ]

        out = subprocess.run(command, check=True, stdout=subprocess.PIPE)
        # logger.info(out.stdout.decode())

        result = re.search(r"Query OK, (\d*) row(s)? affected", out.stdout.decode())
        if not result:
            return 0
        
        export_num = int(result.group(1))
        
        return export_num


class _GbaseReaderRemote:
    """使用工具gccli从gbase数据库导出数据生成文件，需要安装gccli
    """
    def __init__(self, base: EBase, sql: str, filename: str, *, split_word: str="#&") -> None:
        self.base = DATA_BASE_CONF[base]
        self.sql = sql
        self.filename = filename
        self.split_word = split_word
        self.host = HOST_INFO["gbase@133.160.105.32"]
    
    def reader(self):
        remote_file = os.path.join(GCCLI_USE_PATH, os.path.basename(self.filename))

        # gccli -ucbs_4g -pcbsquery -Dquery -h133.160.105.21 -vvv -e "rmt:select * from query.zrz_tmp_011 into outfile '/home/gbase/billing/user/zhaorz/shell/zrz_tmp_011' FIELDS TERMINATED BY ','  WRITEMODE BY OVERWRITES NULL_VALUE ''";
        command = [
            "gccli",
            f"-D{self.base['db']}",
            f"-u{self.base['user']}",
            f"-p{self.base['password']}",
            f"-h{self.base['dsn']}",
            f"-P{self.base['port']}",
            "-vvv",
            "-e",
            f""""rmt:{self.sql} into outfile '{remote_file}' FIELDS TERMINATED BY '{self.split_word}'  WRITEMODE BY OVERWRITES NULL_VALUE ''" """,
        ]

        command_remote = ' '.join(command)
        logger.debug(command_remote)
        ssh = SSH(**self.host)
        stdout, stderr = ssh.exec_command(f"source ~/.bash_profile; {command_remote}")
        
        if stderr:
            raise Exception(f"数据导出报错：{stderr}")

        result = re.search(r"Query OK, (\d*) row(s)? affected", stdout)
        if not result:
            return 0
        
        export_num = int(result.group(1))
        
        # 文件下载到本地
        sftp = FtpTool(**self.host)
        sftp.download_file(self.filename, remote_file)
        
        return export_num


GbaseReader = _GbaseReaderLocal if check_command_exists("gccli") else _GbaseReaderRemote


def migrate(from_base: EBase, sql: str, to_base: EBase, tablename: str, *, columns: str=None, append: bool=True) -> int:
    """在数据库间迁移数据

    Args:
        local_base (EBase): 来源数据库
        sql (str, optional): 迁移数据sql.
        remote_base (EBase): 目的数据库
        tablename (str): 目的数据表
        columns(str): 目的数据表列  Default to None.
        append(bool): 是否追加数据 Default to True.
        
    Returns:
        int: 处理条数
    """
    reader = DbReader(base=from_base, sql=sql)
    writer = DbWriter(base=to_base, tablename=tablename, columns=columns, append=append)
    deal_num = writer.write(reader.read())
    return deal_num


def oracle2Gbase(from_base: EBase, sql: str, to_base: EBase, tablename: str, *, columns: str=None, append: bool=True) -> int:
    """从oracle向gbase迁移数据，可快速处理大批量数据"""
    # 校验数据库类型
    if DATA_BASE_CONF[from_base].get("type", "oracle") != "oracle":
        raise Exception("源数据库非oracle数据库！")

    if DATA_BASE_CONF[to_base].get("type", "oracle") != "gbase":
        raise Exception("目标数据库非gbase数据库！")

    # 数据导出
    filename = os.path.join(SQL_LOAD_OUT_PATH, f"{tablename}-{DATE_CONST.now}.dat")
    o2c = OracleReader2CsvWriter(base=from_base, tablename=tablename, filename=filename, sql=sql, split_word="#&")
    write_num = o2c.write()
    logger.info(f"数据表{tablename}任务导出数据{write_num}条。")
    # 数据导入
    writer = GbaseWriter(base=to_base, tablename=tablename, filename=filename, columns=columns, append=append)
    deal_num = writer.write()
    logger.info(f"数据表{tablename}任务导入数据{deal_num}条。")

    if write_num != deal_num:
        raise Exception("导出数据与导入数据不同！")

    return deal_num


def gbase2Oracle(from_base: EBase, sql: str, to_base: EBase, tablename: str, *, columns: str=None, append: bool=True) -> int:
    """从gbase向oracle迁移数据，可快速处理大批量数据"""
    # 校验数据库类型
    if DATA_BASE_CONF[from_base].get("type", "oracle") != "gbase":
        raise Exception("源数据库非oracle数据库！")

    if DATA_BASE_CONF[to_base].get("type", "oracle") != "oracle":
        raise Exception("目标数据库非gbase数据库！")

    # 数据导出
    filename = os.path.join(SQL_LOAD_OUT_PATH, f"{tablename}-{DATE_CONST.now}.dat")
    reader = GbaseReader(base=from_base, sql=sql, filename=filename)
    export_cnt = reader.reader()
    logger.info(f"数据表{tablename}任务导出数据{export_cnt}条。")

    # 读取导入
    csv_reader = CsvReader(filename=filename, split_word="#&")

    # 数据导入
    writer = DbWriter(base=to_base, tablename=tablename, columns=columns, append=append)
    import_cnt = writer.write(csv_reader.read())
    logger.info(f"数据表{tablename}任务导入数据{import_cnt}条。")

    if export_cnt != import_cnt:
        raise Exception("导出数据与导入数据不同！")

    return import_cnt
