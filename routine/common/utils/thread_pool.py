from concurrent.futures import ThreadPoolExecutor
import threading
from typing import Any

from routine.common.decorator import singleton
from routine.common.logger import logger


# 线程全局锁
thread_lock = threading.Lock()

@singleton
class ThreadPool:
    def __init__(self) -> None:
        # logger.info("创建线程池，最大线程数量：30")
        self._pool = ThreadPoolExecutor(max_workers=30, thread_name_prefix="Work")
        self._task_set = set()

    def submit(self, action, name, *args, **kwargs) -> Any:
        global thread_lock

        with thread_lock:
            # 防止重复提交
            if self.is_submited(name):
                logger.warning(f"任务{name}在线程池中已经存在！")
                return 
            # 将线程名称添加到set中
            self._task_set.add(name)
            # logger.debug(f"将任务{name}提交到线程池。")
            # 将任务提交到线程池
            future = self._pool.submit(action, *args, **kwargs)
            # 为任务添加回调函数
            future.add_done_callback(self._parse(name))
            return future

    def is_submited(self, name: str):
        if name in self._task_set:
            return True
        return False

    def _parse(self, name):
        # 真正的回调函数
        def callback(future):
            # 将线程名称移出set
            try:
                self._task_set.remove(name)
                # logger.debug(f"移除线程任务：{name}")
            except KeyError:
                logger.warning(f"{name}任务在线程池中不存在！")
                
            # logger.info(f"回调函数获取返回值结果：{future.result()}")
        return callback
        
    def shutdown(self, wait: bool=True):
        # logger.info("关闭线程池")
        for task in self._task_set:
            logger.warning(f"线程池中还存在的线程任务：{task}")

        self._pool.shutdown(wait=wait)
        self._task_set.clear()
   
# 全局线程池
logger.info("创建线程池")
thread_pool = ThreadPool()