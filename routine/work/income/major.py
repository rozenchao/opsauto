from routine.common.base import BaseConfigTask
from routine.common.utils.datax import migrate
from routine.common.utils.public import DATE_CONST
from routine.conf.settings import EBase


class MajorCrm(BaseConfigTask):
    """主营收入预测，CRM一次性收入
    """
    def __init__(self) -> None:
        print(DATE_CONST.this_day)
        
    
    def start(self):
        ...
    
    def migrate_income(self):
        """将收管主营收入报表数据拉到卡夫卡
        """
        sql = """
        """
        tablename = "income_zhengxiang_crm_detail"
        migrate(from_base=EBase.INCOME_MYSQL, sql=sql, to_base=EBase.WORK_WK_KAFKAACT, tablename=tablename)


if __name__ == "__main__":
    m = MajorCrm()