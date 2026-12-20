"""
数据库相关功能，目前支持oracel/mysql/oceanbase/gbase等4种数据库
模块提供DatabaseFactory.create_connect静态工厂方法和DbConnect方法装饰器来获取数据库连接
传参为数据库实例枚举，枚举类型为settings.EBase
"""
import os
from abc import ABCMeta, abstractmethod
from copy import deepcopy

import cx_Oracle
import jaydebeapi
import pymysql
from dbutils.pooled_db import PooledDB
from GBaseConnector.GBaseConnection import GBaseConnection
from routine.common.base import BaseSerialize

from routine.common.decorator import Component, components, proxy_lock
from routine.common.logger import logger
from routine.conf.settings import DATA_BASE_CONF, WORK_PATH, EBase


class IDatabase(metaclass=ABCMeta):
    """数据库连接抽象类
    """
    def __init__(self) -> None:
        self.work_db = None
        self.work_cursor = None

    @abstractmethod
    def connect(self, base: EBase) -> None:
        """连接数据并获取游标

        Args:
            base (EBase): 数据库实例
        """
        raise NotImplementedError

    def select(self, sql: str, params: list=[], headers: bool=False, dict_form: bool=False) -> list:
        """执行select语句，并以列表形式返回查询结果

        Args:
            sql (str): sql语句
            params (list, optional): 绑定变量. Defaults to [].
            headers (bool, optional): 查询结果是否包含表头. Defaults to False.
            dict_form (bool, optional): 是否以字典形式返回查询结果，列名是key. Defaults to False.

        Returns:
            list: 查询结果
        """
        self.work_cursor.execute(sql, params)

        result_list = self.work_cursor.fetchall()

        # 获取表头
        if headers or dict_form:
            filed_names = self.headers()

        # 结果添加表头
        if headers:
            result_list.insert(0, filed_names)
        
        # 结果单条数据转换成字典
        result_dict_list = []
        if dict_form:
            for row in result_list:
                result_dict_list.append({ filed_names[i]: row[i] for i in range(0, len(row)) })
            return result_dict_list
        else:
            return result_list

    def select_generator(self, sql: str, params: list=[], headers: bool=False, dict_form: bool=False, linesize: int=10000):
        """执行select语句，返回generator形式的查询结果，处理大批量数据

        Args:
            sql (str): sql语句
            params (list, optional): 绑定变量. Defaults to [].
            headers (bool, optional): 查询结果是否包含表头. Defaults to False.
            dict_form (bool, optional): 是否以字典形式返回查询结果，列名是key. Defaults to False.
            linesize (int, optional): 每次读取的行数. Defaults to 1000
        Returns:
            generator: 查询结果
        """
        self.work_cursor.execute(sql, params)

        # 获取表头
        if headers or dict_form:
            filed_names = self.headers()
        
        datas = self.work_cursor.fetchmany(linesize)

        # 结果添加表头
        if headers:
            datas.insert(0, filed_names)
        
        while datas:
            if dict_form:
                data_dict_list = []
                for row in datas:
                    data_dict_list.append({ filed_names[i]: row[i] for i in range(0, len(row)) })
                yield data_dict_list
            else:
                # mysql多条数据是tuple类型，但是oracle数据库批量执行时数据类型是list，直接转换成list
                yield datas
            
            datas = self.work_cursor.fetchmany(linesize)

    def execute(self, sql: str, params: list=[], commit: bool=True) -> int:
        """执行非select语句

        Args:
            sql (str): sql语句
            params (list, optional): 绑定变量. Defaults to [].
            commit (bool, optional): 是否提交. Defaults to True.

        Returns:
            int: 影响条数
        """
        # self.work_cursor.prepare(sql)
        self.work_cursor.execute(sql, params)
        rowcount = self.work_cursor.rowcount
        if commit:
            self.commit()
        return rowcount

    def executemany(self, sql: str, params: list=[], commit: bool=True) -> int:
        """以绑定变量形式批量执行非select语句

        Args:
            sql (str): sql语句
            params (list, optional): 绑定变量. Defaults to [].
            commit (bool, optional): 是否提交. Defaults to True.

        Returns:
            int: 影响条数
        """
        # self.work_cursor.prepare(sql)
        self.work_cursor.executemany(sql, params)
        rowcount = self.work_cursor.rowcount
        if commit:
            self.commit()
        return rowcount

    def callproc(self, proc: str, params: tuple=()):
        """执行存储过程

        Args:
            proc (str): 存储过程
            params (tuple, optional): 参数. Defaults to ().
        """
        self.work_cursor.callproc(proc, params)

    def headers(self) -> list:
        """查询结果表头

        Returns:
            list: 表头列表
        """
        return [] if not self.work_cursor.description else [header_info[0].lower() for header_info in self.work_cursor.description]

    def description(self) -> list:
        return self.work_cursor.description

    def commit(self) -> None:
        """事务提交
        """
        if self.work_db is not None:
            self.work_db.commit()
    
    def rollback(self) -> None:
        """事务回滚
        """
        if self.work_db is not None:
            self.work_db.rollback()

    def release(self) -> None:
        """释放数据库连接
        """
        if self.work_cursor:
            self.work_cursor.close()
        if self.work_db:
            self.work_db.close()
        
    def __del__(self):
        # print('释放数据库连接')
        self.release()

    def execute_series(self, sqls:str) -> None:
        """连续执行多条非select语句，语句以;隔开

        Args:
            sql (str): 多条sql语句
        """
        for sql in sqls.split(';'):
            if sql is not None and sql.strip():
                self.work_cursor.execute(sql)
                self.commit()


@Component('oracle')
class Oracle(IDatabase):
    """oracle数据库连接
    """
    @proxy_lock()
    def connect(self, base: EBase) -> None:
        # 读取配置
        user = DATA_BASE_CONF[base]['user']
        password = DATA_BASE_CONF[base]['password']
        dns = DATA_BASE_CONF[base]['dsn']
        # 获取连接
        self.work_db = cx_Oracle.connect(user, password, dns)
        self.work_cursor = self.work_db.cursor()

    def declareVarchar(self):
        """声明oracle varchar变量
        """
        return self.work_cursor.var(cx_Oracle.STRING)

    def declareNumber(self):
        """声明oracle int变量
        """
        return self.work_cursor.var(cx_Oracle.NUMBER)

    def declareChar(self):
        """声明oracle char变量
        """
        return self.work_cursor.var(cx_Oracle.FIXED_CHAR)

    def declareDate(self):
        """声明oracle date变量
        """
        return self.work_cursor.var(cx_Oracle.DATETIME)

    def declareClob(self):
        """声明oracle clob变量
        """
        return self.work_cursor.var(cx_Oracle.CLOB)


@Component('mysql')
class Mysql(IDatabase):
    """mysql数据库连接
    """
    @proxy_lock()
    def connect(self, base: EBase) -> None:
        # 读取配置
        user = DATA_BASE_CONF[base]['user']
        password = DATA_BASE_CONF[base]['password']
        port = DATA_BASE_CONF[base]['port'] or 3306
        host = DATA_BASE_CONF[base]['host']
        db = DATA_BASE_CONF[base]['db']

        # 获取连接
        # TODO:发送邮件时会添加代理，mysql是通过socket来连接的，如果添加代理连接会报错，所以在连接mysql之前重置下代理
        # 如果多线程同时发送邮件和连接mysql时可能还是有问题，考虑加个全局的线程锁装饰器，使用socket的方法都加上锁
        # from routine.lib import socks
        # socks.setdefaultproxy()
        self.work_db = pymysql.connect(host=host, port=port, user=user, password=password, charset='utf8', database=db)
        self.work_cursor = self.work_db.cursor()

    def select(self, sql: str, params: list=[], headers: bool=False, dict_form: bool=False) -> list:
        """执行select语句，并以列表形式返回查询结果

        Args:
            sql (str): sql语句
            params (list, optional): 绑定变量. Defaults to [].
            headers (bool, optional): 查询结果是否包含表头. Defaults to False.
            dict_form (bool, optional): 是否以字典形式返回查询结果，列名是key. Defaults to False.

        Returns:
            list: 查询结果
        """
        self.work_cursor.execute(sql, params)

        result_list = self.work_cursor.fetchall()

        # mysql数据结果是tuple类型，转换成list
        result_list = list(result_list)

        # 获取表头
        if headers or dict_form:
            filed_names = self.headers()

        # 结果添加表头
        if headers:
            result_list.insert(0, filed_names)
        
        # 结果单条数据转换成字典
        result_dict_list = []
        if dict_form:
            for row in result_list:
                result_dict_list.append({ filed_names[i]: row[i] for i in range(0, len(row)) })
            return result_dict_list
        else:
            return result_list

    def select_generator(self, sql: str, params: list=[], headers: bool=False, dict_form: bool=False, linesize: int=10000):
        """执行select语句，返回generator形式的查询结果，处理大批量数据

        Args:
            sql (str): sql语句
            params (list, optional): 绑定变量. Defaults to [].
            headers (bool, optional): 查询结果是否包含表头. Defaults to False.
            dict_form (bool, optional): 是否以字典形式返回查询结果，列名是key. Defaults to False.
            linesize (int, optional): 每次读取的行数. Defaults to 1000
        Returns:
            generator: 查询结果
        """
        self.work_cursor.execute(sql, params)

        # 获取表头
        if headers or dict_form:
            filed_names = self.headers()
        
        datas = self.work_cursor.fetchmany(linesize)
        # mysql数据结果是tuple类型，转换成list
        datas = list(datas)

        # 结果添加表头
        if headers:
            datas.insert(0, filed_names)
        
        while datas:
            if dict_form:
                data_dict_list = []
                for row in datas:
                    data_dict_list.append({ filed_names[i]: row[i] for i in range(0, len(row)) })
                yield data_dict_list
            else:
                # mysql多条数据是tuple类型，但是oracle数据库批量执行时数据类型是list，直接转换成list
                yield datas
            
            datas = self.work_cursor.fetchmany(linesize)
            datas = list(datas)


# @Component('oceanbase')
# class OceanBase(IDatabase):
#     """oceanbase连接
#     """
#     @proxy_lock()
#     def connect(self, base: EBase) -> None:
#         self.work_db = OCEANBASE_POOL.connection()
#         self.work_cursor = self.work_db.cursor()

#     # @proxy_lock()
#     # def connect(self, base: EBase) -> None:
#     #     # 读取配置
#     #     dirver = 'com.alipay.oceanbase.jdbc.Driver'
#     #     url = DATA_BASE_CONF[base]['url']  # IP地址:端口/用户?
#     #     user = DATA_BASE_CONF[base]['user']  # "用户@租户#集群"
#     #     password = DATA_BASE_CONF[base]['password']  # "密码"
#     #     jarFile = os.path.join(WORK_PATH, "lib/oceanbase-client-1.1.10.jar")
#     #     # 获取连接
#     #     self.work_db = jaydebeapi.connect(dirver, url, [user, password], jarFile)
#     #     # 将自动提交模式修改为False
#     #     self.work_db.jconn.setAutoCommit(False)
#     #     self.work_cursor = self.work_db.cursor()
#     #     # 设置超时时间 微秒
#     #     self.work_cursor.execute('set session ob_query_timeout = 2400000000;')
#     #     self.work_cursor.execute('set session ob_trx_timeout = 2400000000;')


# 多线程中使用OB数据库连接有问题，无法正常关闭JVM虚拟机，使用数据库连接池解决
class OceanbasePool:
    """给配置中所有oceanbase类型数据库都创建一个连接池"""
    def __init__(self):
        self.pool: dict[EBase, PooledDB] = {}
        # self._init_connect()  测试，先把连接池注释掉
        
    def _init_connect(self):
        for base_key, base_conf in DATA_BASE_CONF.items():
            if base_conf.get("type", "oracle") == "oceanbase":
                self.pool[base_key] = PooledDB(
                    creator=self._create_connection(base_conf), # 使用自定义创建函数
                    maxconnections=10,          # 最大连接数
                    mincached=1,                # 初始空闲连接
                    maxcached=3,                # 当空闲连接超过这个数值时，多余的空闲连接会被真正关闭而不是保留在连接池中。
                    blocking=True,              # 连接池满时等待
                    ping=4,                     # 使用前自动检查连接有效性
                    maxusage=30,                # 连接最多使用次数，满足后重建
                    reset=True,                 # 连接归还连接池时，如果事务未提交的话自动回滚
                )
    
    def _create_connection(self, base_conf: dict):
        def wrapper():
            # JDBC连接参数（根据实际配置修改）
            jdbc_class = 'com.alipay.oceanbase.jdbc.Driver'
            jdbc_url = base_conf['url']
            auth = [base_conf['user'], base_conf['password']]
            jar_path = os.path.join(WORK_PATH, "lib/oceanbase-client-1.1.10.jar")
            # 创建原始连接
            conn = jaydebeapi.connect(jdbc_class, jdbc_url, auth, jar_path)
            # 关闭自动提交（核心配置）
            conn.jconn.setAutoCommit(False)  # 通过底层Java Connection对象操作
            # 可选：设置其他连接参数
            # conn.jconn.setTransactionIsolation(conn.jconn.TRANSACTION_READ_COMMITTED)
            return conn
        return wrapper
    
    def close(self):
        for pool in self.pool.values():
            pool.close()


logger.info("创建OceanBase连接池")
OCEANBASE_POOL = OceanbasePool()


@Component('oceanbase')
class OceanBase(IDatabase):
    """oceanbase连接
    """
    @proxy_lock()
    def connect(self, base: EBase) -> None:
        self.work_db = OCEANBASE_POOL.pool[base].connection()
        self.work_cursor = self.work_db.cursor()
        
        # 设置超时时间 微秒
        self.work_cursor.execute('set session ob_query_timeout = 2400000000;')
        self.work_cursor.execute('set session ob_trx_timeout = 2400000000;')
         
         
@Component('gbase')
class Gbase(IDatabase):
    """gbase连接
    """
    @proxy_lock()
    def connect(self, base: EBase) -> None:
        # 读取配置
        config = {'host': DATA_BASE_CONF[base]['dsn'],
                  'user': DATA_BASE_CONF[base]['user'],
                  'passwd': DATA_BASE_CONF[base]['password'],
                  'port': DATA_BASE_CONF[base]['port'],
                  'database': DATA_BASE_CONF[base]['db'],
                  'charset': 'utf8',
                  'connection_timeout': 1800,
                  "autocommit": False
                  }
        # 获取连接
        self.work_db = GBaseConnection()
        self.work_db.connect(**config)
        self.work_cursor = self.work_db.cursor()

    def headers(self) -> list:
        result_headers = []
        if self.work_cursor.description:
            # gbase的表头是byte类型
            result_headers = [str(header_info[0], encoding='utf-8') for header_info in self.work_cursor.description]
        return result_headers


class DatabaseFactory:
    """数据库连接工厂
    """
    @staticmethod
    def create_connect(base: EBase) -> IDatabase:
        """创建数据库连接

        Args:
            base (EBase): 数据库实例
        """
        db_info = DATA_BASE_CONF.get(base, None)
        if not db_info:
            raise Exception('未查询到数据库配置信息')
        
        db_type = db_info.get('type', 'oracle')

        # 从全局组件变量中获取已注册的数据库组件并实例化
        if db_type not in components.keys():
            raise Exception(f'未注册的数据库组件：{db_type}')
        db = components.get(db_type)()
        db.connect(base)

        return db


class DbOperators:
    """通过xml配置文件执行数据库操作
    Args:
        base (EBase): 数据库连接
        sql_file (str): sql配置文件
    """
    def __init__(self, base: EBase, serialize: BaseSerialize) -> None:
        self.db = DatabaseFactory.create_connect(base)
        self.serialize = serialize
        self.__init_content()

    def __init_content(self):
        """初始化sql配置文件
        """
        sql_dict = self.serialize.to_dict()
        # select语句配置
        self.select_dict = sql_dict.get('select')[0] if 'select' in sql_dict.keys() else {}
        # update,insert,delete单语句配置
        self.execute_dict = sql_dict.get('update')[0] if 'update' in sql_dict.keys() else {}
        # update,insert,delete多语句配置
        self.series_dict = sql_dict.get('series')[0] if 'series' in sql_dict.keys() else {}
        # 存储过程配置
        self.proc_dict = sql_dict.get('procedure')[0] if 'procedure' in sql_dict.keys() else {}

        # 其他配置语句，因为是后加的，没有直接修改原代码，只添加了新代码
        self.others_sql = {}
        for key, value in sql_dict.items():
            if key not in ("select", "update", "series", "procedure"):
                self.others_sql.update({key: value})
    
    def select(self, node_name: str, params: list=[], headers: bool=False, dict_form: bool=False, sql_format: dict={}) -> list:
        """执行select语句

        Args:
            node_name (str): sql语句节点名称
            params (list, optional): 绑定变量. Defaults to [].
            headers (bool, optional): 查询结果是否包含表头. Defaults to False.
            dict_form (bool, optional): 是否以字典形式返回查询结果，列名是key. Defaults to False.
            sql_format(dict, optional): 动态语句替换关键字
        Returns:
            list: 查询结果
        """
        if node_name not in self.select_dict.keys():
            raise Exception(f"{node_name}语句未配置！")
        
        sql = self.select_dict.get(node_name)
        if sql_format:
            sql = sql.format(**sql_format)

        logger.debug(sql)

        result = self.db.select(sql, params, headers, dict_form)
        return result

    def execute(self, node_name: str, params: list=[], commit: bool=True, sql_format: dict={}) -> int:
        """执行update/insert/delete语句

        Args:
            node_name (str): sql语句节点名称
            params (list, optional): 绑定变量. Defaults to [].
            commit (bool, optional): 是否提交. Defaults to True.
            sql_format(dict, optional): 动态语句替换关键字
        Returns:
            int: 影响条数
        """
        if node_name not in self.execute_dict.keys():
            raise Exception(f"{node_name}语句未配置！")
        
        sql = self.execute_dict.get(node_name)
        if sql_format:
            sql = sql.format(**sql_format)
        
        logger.debug(sql)

        cnt = self.db.execute(sql, params, commit)    
        return cnt

    def execute_series(self, node_name: str, sql_format: dict={}) -> None:
        """执行多条非select语句

        Args:
            node_name (str): sql语句节点名称
            sql_format(dict, optional): 动态语句替换关键字
        """
        if node_name not in self.series_dict.keys():
            raise Exception(f"{node_name}语句未配置！")

        sql = self.series_dict.get(node_name)
        if sql_format:
            sql = sql.format(**sql_format)

        logger.debug(sql)

        self.db.execute_series(sql)    

    def commit(self) -> None:
        """事务提交
        """
        self.db.commit()
    
    def rollback(self) -> None:
        """事务回滚
        """
        self.db.rollback()
    
    def callproc(self, node_name: str, sql_format: dict={}, db_other: IDatabase=None) -> list:
        """根据配置执行存储过程

        Args:
            node_name (str): 存储过程节点名称
            sql_format (dict, optional): 动态语句替换关键字. Defaults to {}.
            db_other (IDatabase, optional): 使用其它数据库连接执行存储过程
        Returns:
            list: 存储过程参数值
        """
        if node_name not in self.proc_dict.keys():
            raise Exception(f"{node_name!r}存储过程未配置！")
        
        proc_info = self.proc_dict.get(node_name)[0]
        name = proc_info.get("name")
        in_params = proc_info.get("inp")
        out_params = proc_info.get("outp")  

        # 如果db_other不为空，则使用db_other连接
        db_real = db_other if db_other else self.db

        # 组装存储过程参数
        params = []
        if in_params is not None:
            params.extend([param.get("value").format(**sql_format) for param in in_params])
        
        if out_params is not None:
            params.extend([ db_real.declareNumber() if param.get("type") == "number" else db_real.declareVarchar() for param in out_params ])

        # logger.debug(f"{sql_format}, {id(sql_format)}, out_params:{id(out_params)}, params:{id(params)}")

        # 调用存储过程
        logger.debug(f"存储过程：{name!r}，参数：{params}")
        db_real.callproc(name, params)
        logger.debug(f"存储过程{name!r}执行结果：{params}")

        # 根据配置检查执行结果
        if out_params is not None:
            # 多线程时proc_dict变量是共享变量，所以获取到的out_params也是共享变量，不要直接改变out_params
            out_params_copy = deepcopy(out_params)
            out_params_copy.reverse()
            for index, param in enumerate(out_params_copy):
                if param.get("value") is not None:
                    param_value = int(param.get("value")) if param.get("type") == "number" else param.get("value")
                    if params[-(index+1)].getvalue() != param_value:
                        raise Exception(f"存储过程执行报错：结果如下：{params}")
                    
        return params

    def seek_sql(self, node_name: str, sql_type: str, sql_format: dict={}) -> str:
        """根据节点名字获取配置的sql语句

        Args:
            node_name (str): 节点名字
            sql_type (str): sql类型，如：select,update,series,others
            sql_format(dict, optional): 动态语句替换关键字，others取出来是sql变量形式不定，不支持动态替换
        Returns:
            str: sql语句
        """
        if sql_type == "select":
            sql = self.select_dict.get(node_name, "")
        elif sql_type == "update":
            sql = self.execute_dict.get(node_name, "")
        elif sql_type == "series":
            sql = self.series_dict.get(node_name, "")
        elif sql_type == "others":
            sql = self.others_sql.get(node_name, None)
        else:
            raise Exception("未知的sql类型！")

        if sql_format and sql_type != "others":
            sql = sql.format(**sql_format)

        logger.debug(sql)
        
        return sql

    def executemany(self, node_name: str, params: list=[], commit: bool=True, sql_format: dict={}) -> int:
        if node_name not in self.execute_dict.keys():
            raise Exception(f"{node_name}语句未配置！")
        
        sql = self.execute_dict.get(node_name)
        if sql_format:
            sql = sql.format(**sql_format)
        
        logger.debug(sql)

        cnt = self.db.executemany(sql, params, commit)
        return cnt


class DbConnect:
    """数据库连接装饰器
    装饰的函数需要命名一个db=None的数据库连接参数，调用函数时不用传递该参数，装饰器会自动生成该参数
    """
    def __init__(self, base: EBase=EBase.WORK_WK_KAFKAACT, serialize: BaseSerialize=None) -> None:
        self.__base = base
        self.__serialize = serialize
    
    def __call__(self, func):
        def iner(*args, **kwargs):
            if self.__serialize:
                db = DbOperators(self.__base, self.__serialize)
            else:
                db = DatabaseFactory.create_connect(self.__base)
            kwargs.update({'db': db})
            result = func(*args, **kwargs)
            return result
        return iner


@DbConnect()
def send_message(numberList, message, db: IDatabase=None):
    """
    发送短信，直接传号码列表，批量号码发送
    """
    for number in numberList:
        sql = f'''
        insert into UCR_ACT5.TI_T_SMS
        values(to_char(to_number(to_char(sysdate, 'yyyy')) - 1) || to_char(sysdate, 'MMdd') || WORK_WK.SEQ_SENDSMS_ACT5_ID.NEXTVAL,'0371',
            '0','11',1,2,1,'00','{number}','001','GS','02','0',to_char(sysdate,'yyyy-mm-dd hh24:mi:ss')||'  {message}',null,1,null,null,null,
            0,sysdate,null,null,sysdate,null,null,
            '0',null,null,null,null,to_char(sysdate, 'yyyymmdd'),TO_NUMBER(TO_CHAR(SYSDATE, 'MM')),null)
        '''
        db.execute(sql)
