from .database import DbOperators, DatabaseFactory, IDatabase
from .office import ExcelFactory
from .serialize import SerializeFactory
from .base import BaseConfigTask
from routine.conf.settings import EBase


__all__ = ['DbConnect', 'DatabaseFactory', 'ExcelFactory', 'SerializeFactory', 'BaseConfigTask']


class DbConnect:
    """数据库连接装饰器
    装饰的函数需要命名一个db=None的数据库连接参数，调用函数时不用传递该参数，装饰器会自动生成该参数
    """
    def __init__(self, base: EBase=EBase.MYSQL, sql_file: str=None):
        self._base = base
        self._sql_file = sql_file
    
    def __call__(self, func):
        def iner(*args, **kwargs):
            if self._sql_file:
                serialize = SerializeFactory.create_serialize(self._sql_file)
                db = DbOperators(self._base, serialize)
            else:
                db = DatabaseFactory.create_connect(self._base)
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