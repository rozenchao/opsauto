import os
from routine.common.base import BaseConfigTask
from routine.common.database import EBase, DbConnect, DbOperators
from routine.conf.settings import SQL_XML_PATH
from routine.common.serialize import SerializeFactory


@DbConnect(base=EBase.HWBILLING_KAFKAACT, 
           serialize=SerializeFactory.create_serialize(os.path.join(SQL_XML_PATH, "data_chk.xml")))
class ZeroAcctChk(BaseConfigTask):
    def __init__(self, db=None) -> None:
        self.db: DbOperators = db
    
    def start(self):
        cnt = self.db.select("zero_chk_cnt")[0][0]
        if cnt == 0:
            raise Exception("本次核查无异常记录，抛出异常，不再发送邮件")
        
        # 将稽核到的异常数据插入数据表
        self.db.execute("zero_acct_nodeal")
    

if __name__ == "__main__":
    z = ZeroAcctChk()
    z.start()
