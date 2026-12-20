from routine.common.base import BaseConfigTask
from routine.common.utils.thread_pool import thread_pool
from routine.common.logger import logger
import time
from routine.common.database import DatabaseFactory, EBase


class TestTask(BaseConfigTask):
    def start(self):
        logger.info("start test task")
        # time.sleep(300)
        
        futures = []
        for i in range(5):
            future = thread_pool.submit(self.test_thread, f"测试{i}线程", i)
            futures.append(future)

        for f in futures:
            f.result()
        
        logger.info("end test task")

    def test_thread(self, part: int) -> None:
        for i in range(10):
            logger.info(f"线程{part}，sleep {i}")
            time.sleep(1)
    
    def test_gbase(self):
        sql = "insert into query.zrz_test(col, col1) values (%s, %s)"
        datas = [("a", 1), ("b", 2)]
        db = DatabaseFactory.create_connect(EBase.QUERY_GBASE)

        # datas = [
        #     (1,'test data 1'),
        #     (2,'test data 2'),
        #     (3,'test data 3')
        #     ]
        # sql = "INSERT INTO datas(id,name) VALUES (%s,'%s')"
        # cursor.executemany(sql, datas)

        # db.execute(sql)
        db.executemany(sql, datas)


if __name__ == "__main__":
    t = TestTask()
    t.test_gbase()
