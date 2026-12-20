"""任务配置解析及调度
"""
import errno
from multiprocessing import Process
import os
import signal
import time
import traceback
import threading

from routine.common.logger import logger
from routine.common.serialize import SerializeFactory
from routine.common.task.status import TaskPrepareStatus, TaskStatus, TaskProcStatus
from routine.common.utils.thread_pool import thread_pool
from routine.conf.settings import TASK_XML_PATH, WORK_PATH, MESSAGE_NUMBER_SELF
from routine.common.database import send_message, OCEANBASE_POOL


# def wait_child(signum, frame):
#     """process调用子进程时，如果没有wait，会产生僵尸进程
#     通过处理 SIGCHLD 信号，在处理程序中调用 wait 系统调用来清除僵尸进程。
#     处理 SIGCHLD 信号
#     子进程退出时系统会向父进程发送 SIGCHLD 信号，父进程可以通过注册 SIGCHLD 信号处理程序，在信号处理程序中调用 wait
#     系统调用来清理僵尸进程
#     """
#     logger.debug('receive SIGCHLD')
#     try:
#         while True:
#             # -1 表示任意子进程
#             # os.WNOHANG 表示如果没有可用的需要 wait 退出状态的子进程，立即返回不阻塞
#             cpid, status = os.waitpid(-1, os.WNOHANG)
#             if cpid == 0:
#                 logger.debug('no child process was immediately available')
#                 break
#             exitcode = status >> 8
#             logger.debug('child process %s exit with exitcode %s', cpid, exitcode)
#     except OSError as e:
#         if e.errno == errno.ECHILD:
#             logger.debug('current process has no existing unwaited-for child processes.')
#         else:
#             raise
#     logger.debug('handle SIGCHLD end')


class TaskHandle:
    """任务处理类

    Args:
        file_name (str): 任务配置文件
        handle (bool, optional): 是否手工执行. Defaults to False.
    """
    def __init__(self, file_name: str, handle: bool=False) -> None:
        self.file_name = file_name
        self.serialize = SerializeFactory.create_serialize(file_name, read_only=handle)
        self.handle = handle

        # 手工执行不判断是否符合执行条件，直接从下一个状态开始执行，且不修改xml文件
        # 手工执行不修改xml是使用xml的只读属性控制的
        if self.handle:
            self.current_status = TaskProcStatus()
        else:
            self.current_status = TaskPrepareStatus()
    
    def __str__(self) -> str:
        task_model = self.serialize.to_model()
        return f"下次执行时间：{task_model.next_date:20s} 状态：{task_model.status:2s} 文件：{os.path.relpath(self.file_name, TASK_XML_PATH):40s} 名称：{task_model.name:20s} "
        
    def run(self):
        """根据配置文件运行任务
        """
        while True:
            try:
                nextStatus = self.current_status.exec(self.serialize)
            except Exception:
                logger.error(traceback.format_exc())
                break

            if nextStatus:
                self.current_status = nextStatus
            else:
                # logger.info("退出程序")
                break
    
    def is_running(self):
        task_model = self.serialize.to_model()
        if  task_model.status == TaskStatus.DEALING.value:
            # print(f"{task_model.name} {task_model.next_date}")
            # print(self)
            return True
        return False


class TaskDispatch:
    """任务调度类
    """

    def collect_task(self, sonPath='.') -> list:
        """收集目录下所有xml任务配置文件

        Args:
            sonPath (str, optional): 子目录. Defaults to '.'.

        Returns:
            list: 任务配置文件列表
        """
        task_list = []
        fileList = os.listdir(os.path.join(TASK_XML_PATH, sonPath))
        for f in fileList:
            if os.path.isfile(os.path.join(TASK_XML_PATH, sonPath, f)):
                if f[-4:] == '.xml':
                    task_list.append(os.path.join(sonPath, f))
            elif os.path.isdir(os.path.join(TASK_XML_PATH, sonPath, f)):
                task_list.extend(self.collect_task(os.path.join(sonPath, f)))
        return task_list

    def startup(self):
        """调度程序常驻进程
        """
        # 通过stop文件判断程序退出
        stop_file = os.path.join(WORK_PATH, "conf", "stop")
        # 启动前先删除stop文件
        if os.path.exists(stop_file):
            os.remove(stop_file)

        logger.info("调度程序启动！")
        logger.info(f"任务配置文件目录：{TASK_XML_PATH}")

        # 注册子进程退出的回调函数，在回调函数中调用waitpid方法，处理process产生的僵尸进程
        # signal.signal(signal.SIGCHLD, wait_child)

        while True:
            logger.info('开始扫描任务配置文件并装载到线程池')

            task_file_list = self.collect_task()
            for file_name in task_file_list:
                try:
                    handle = TaskHandle(os.path.join(TASK_XML_PATH, file_name))
                except Exception as e:
                    message = f"{file_name}任务解析失败:{str(e)}"
                    logger.error(message)
                    send_message(MESSAGE_NUMBER_SELF, message)

                # handle.run()
                # future = thread_pool.submit(handle.run)
                # print(future.result())

                # 使用线程调用paramiko模块登陆远程主机之后，任务结束之后感觉有锁一直没有释放，下次执行时会死锁，目前没有排查出原因，先使用进程调用
                # 该问题已经排查出来，是邮件发送时设置了代理，发送之后再登陆远程主机就是通过代理机登陆的，但是代理机不是白名单，无法登陆。
                # 已经通过添加全局代理锁来解决。
                # if os.path.basename(file_name) == "ictimport.xml":
                #     proc = Process(target=handle.run)
                #     proc.start()
                # else:
                # t = threading.Thread(target=handle.run)
                # t.setName(os.path.basename(file_name))
                # t.start()

                thread_pool.submit(handle.run, file_name)
            
            logger.info('任务配置文件扫描完毕，sleep 60s')
            time.sleep(60)
                
            # 打印当前活动的线程信息
            # for t in threading.enumerate():
            #     if t.name != "MainThread":
            #         logger.info(f"running thread name: {t.name}, id: {t.ident}, alive: {t.isAlive()}")

            # 遍历set时如果set发生变化，会报错：Set changed size during iteration，直接复制一个set进行遍历
            # for t in thread_pool._task_set.copy():
            #     logger.info(f"running thread name: {t}")

            # time.sleep(30)
             
            if os.path.exists(stop_file):
                logger.info("检测到stop文件，调度程序退出！")

                # 关闭OB连接池
                OCEANBASE_POOL.close()
                logger.info("关闭OceanBase数据库连接池")

                # 关闭进程池
                thread_pool.shutdown()
                logger.info("关闭线程池")
                break

    def list_task(self, running: bool=False):
        task_file_list = self.collect_task()
        for file_name in task_file_list:
            handle = TaskHandle(os.path.join(TASK_XML_PATH, file_name))

            if running and handle.is_running():
                print(handle)
            
            if not running:
                print(handle)
