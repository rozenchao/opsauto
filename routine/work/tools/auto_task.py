

from abc import ABC, abstractmethod
from datetime import datetime
import enum
import os
from dataclasses import dataclass, asdict, field
import time
import traceback
import operator
from routine.common.base import BaseConfigTask
from routine.common.database import DbConnect, DbOperators, DatabaseFactory, send_message
from routine.common.serialize import SerializeFactory
from routine.conf.settings import SQL_XML_PATH, EBase, HOST_INFO
from routine.common.logger import logger
from routine.common.utils.thread_pool import thread_pool
from routine.common.ssh import SSH
from routine.common.utils.public import DATE_CONST, get_params, safe_format


@dataclass
class AutoTaskConfig:
    """表td_autotask_config"""
    task_type: str
    task_type_sub: str
    seq_no: int
    task_id: str
    task_name: str
    exec_mode: str
    exec_nextdate: datetime
    exec_interval: str
    program_hostip: str
    program_hostuser: str
    program_path: str
    program_type: str
    show_tns: str
    show_sql: str
    start_date: datetime
    end_date: datetime
    is_periph_intf: str
    is_valid: str
    hw_person: str
    hw_telno: str
    lt_person: str
    lt_telno: str
    exec_status: str
    exec_timestamp: str
    exec_maxduration: int
    insert_time: datetime
    update_time: datetime
    reserver1: str
    reserver2: str
    reserver3: str


@dataclass
class AutoTaskRecord:
    """表td_autotask_exec_record"""
    task_id: str = ""
    task_timestamp: str = ""
    task_status: str = ""
    exec_starttime: datetime = field(default_factory=datetime.now)
    exec_endtime: datetime = field(default_factory=datetime.now)
    exec_duration: int = 0
    exec_remark: str = ""
    alarm_time: datetime = None
    alarm_content: str = ""
    update_time: datetime = field(default_factory=datetime.now)
    reserver1: str = ""
    reserver2: str = ""
    reserver3: str = ""


@dataclass
class AutoTaskResult:
    """表td_autotask_check_result"""
    task_id: str = ""
    task_timestamp: str = ""
    check_itemid: int = 99
    check_itemname: str = "程序执行异常"     # 只有程序异常的时候才写这张表
    check_detail:str = ""
    check_result: str = "0"
    check_remark: str = ""
    check_date: datetime = field(default_factory=datetime.now)
    check_adjust_result: str = ""
    check_adjust_remark: str = ""
    check_adjust_person: str = ""
    check_adjust_date: datetime = None


class ETaskState(enum.Enum):
    START_EXEC = '1'          # 开始执行
    EXECING = '2'             # 执行中
    EXEC_SUCCESS = '3'        # 执行成功
    EXEC_FAILED = '4'         # 执行失败
    WARNING = '5'             # 告警确认
    START_FAILED = '6'        # 启动失败
    WAIT_EXEC = '7'           # 待执行


@DbConnect(base=EBase.WORK_TEST_KAFKAACT, 
           serialize=SerializeFactory.create_serialize(os.path.join(SQL_XML_PATH, "tools", "auto_task.xml")))
class AutoTaskMain(BaseConfigTask):
    def __init__(self, db: DbOperators=None) -> None:
        self.db = db
        
    def start(self):
        # 查询所有需要处理的批次任务
        task_configs = self.db.select("wait_exec_tasks", dict_form=True)
        if not task_configs:
            return
        
        # 提交线程启动任务
        for task_config in task_configs:
            task = AutoTaskConfig(**task_config)
            name = f"{task.task_id}-{task.task_name}"
            thread_pool.submit(self.start_machine, name, task)
    
    def start_machine(self, task: AutoTaskConfig):
        """启动状态机"""
        logger.info(f"{task.task_name!r}调度任务启动")
        machine = TaskMachine(task)
        machine.start()
        time.sleep(1)


class TaskMachine:
    """任务状态机"""
    def __init__(self, task: AutoTaskConfig) -> None:
        self.task = task
        self.db = DbOperators(base=EBase.WORK_TEST_KAFKAACT,
                              serialize=SerializeFactory.create_serialize(os.path.join(SQL_XML_PATH, "tools", "auto_task.xml")))
    
        self.record: AutoTaskRecord = None
        self.result: AutoTaskResult = None

        # 初始状态
        self.current_state = TaskInitState(self.db, self.task, self.record, self.result)

    def start(self):
        while self.current_state:
            try:
                self.current_state = self.current_state.exec()
            except Exception as e:
                # 未知异常
                logger.error(traceback.format_exc())
                break


class TaskState(ABC):
    def __init__(self, 
                 db: DbOperators, 
                 task: AutoTaskConfig,
                 recoed: AutoTaskRecord,
                 result: AutoTaskResult ) -> None:
        self.task = task
        self.db = db
        self.record = recoed
        self.result = result
    
    def exec(self):
        try:
            return self.exec_real()
        except Exception as e:
            self.task.exec_status = ETaskState.EXEC_FAILED.value
            except_info = str(e).replace(';', ',').replace("'", '"')
            self.task.reserver3 = f"未知异常：{except_info}"
            self.update_status()
            raise e
    
    @abstractmethod
    def exec_real(self):
        ...

    def update_status(self):
        """更新执行情况"""
        # config
        self.task.update_time = datetime.now()
        if self.task.exec_status == ETaskState.EXEC_SUCCESS.value:
            self.task.exec_nextdate = self.db.select("task_next_date", sql_format=asdict(self.task))[0][0]
        columns = ["exec_nextdate", "exec_status", "exec_timestamp", "update_time", "task_id"]
        self.db.execute(node_name="upt_task_config", params=get_params(columns, asdict(self.task)))

        # record 
        self.record.task_status = self.task.exec_status
        self.record.exec_endtime = datetime.now()
        self.record.exec_duration = round((self.record.exec_endtime - self.record.exec_starttime).total_seconds(), 0)
        self.record.update_time = datetime.now()
        columns = ["task_status", "exec_endtime", "exec_duration", "update_time", "task_id", "task_timestamp"]
        self.db.execute(node_name="upt_task_record", params=get_params(columns, asdict(self.record)))

        # result 
        message = ""
        if self.task.exec_status in ( ETaskState.START_FAILED.value, ETaskState.EXEC_FAILED.value ):
            self.result.check_date = datetime.now()
            self.db.execute(node_name="insert_task_result", params=asdict(self.result))

            message = f"调度任务：{self.task.task_name}，时长：{self.record.exec_duration}s，执行失败，结果：{self.result.check_detail}"

        # message
        if self.task.exec_status == ETaskState.EXEC_SUCCESS.value:
            message = f"调度任务：{self.task.task_name}，时长：{self.record.exec_duration}s，执行成功"

        if self.task.hw_telno and message:
            number_list = self.task.hw_telno.split(',')
            send_message(number_list, message)


class TaskInitState(TaskState):
    """初始化数据"""
    def exec_real(self):
        logger.info(f"{self.task.task_name!r}初始化数据")
        # 生成任务唯一标识
        self.task.exec_timestamp = DATE_CONST.timestamp("YYMMDDHHmmss")
        self.task.exec_status = ETaskState.EXECING.value

        # 初始化record记录
        self.record = AutoTaskRecord()
        self.record.task_id = self.task.task_id
        self.record.task_timestamp = self.task.exec_timestamp
        self.record.task_status = ETaskState.EXECING.value
        
        # 初始化result记录
        self.result = AutoTaskResult()
        self.result.task_id = self.task.task_id
        self.result.task_timestamp = self.task.exec_timestamp
    
        # 更新配置表状态
        columns = ["exec_status", "exec_timestamp", "update_time", "task_id"]
        self.db.execute(node_name="init_task_config", params=get_params(columns, asdict(self.task)))

        # 初始化记录表日志
        self.db.execute(node_name="insert_task_record", params=asdict(self.record))  
        
        return TaskExecState(self.db, self.task, self.record, self.result)


class TaskExecState(TaskState):
    """调用远程脚本"""
    def exec_real(self):
        # 获取主机配置
        host = f"{self.task.program_hostuser}@{self.task.program_hostip}"
        command = self.task.program_path

        host_config = HOST_INFO.get(host)
        if not host_config:
            self.task.exec_status = ETaskState.START_FAILED.value
            self.result.check_detail = f"{host}主机未配置，请联系管理员！"
            self.update_status()
            return
        
        logger.info(f"{self.task.task_name!r}调用远程脚本")
        ssh = SSH(**host_config)
        _, err_info = ssh.exec_command(command)

        logger.info(f"{self.task.task_name!r}远程脚本执行完毕，错误信息：{err_info}")

        # 报错信息
        if err_info:
            self.task.exec_status = ETaskState.EXEC_FAILED.value
            self.result.check_detail = f"程序执行报错信息：{err_info}"
            self.update_status()
            return
        
        self.task.exec_status = ETaskState.EXEC_SUCCESS.value
        self.update_status()


@dataclass
class AutoTaskCheckConfig:
    task_id: str
    check_itemid: int
    check_itemname: str
    check_detail: str
    check_sql: str
    check_threshold: str
    check_remark: str


@DbConnect(base=EBase.WORK_TEST_KAFKAACT, 
           serialize=SerializeFactory.create_serialize(os.path.join(SQL_XML_PATH, "tools", "auto_task.xml")))
class AutoTask:
    """调度任务装饰器，实现在装饰的任务执行前后更新任务配置，记录执行日志，并根据校验配置校验数据"""
    def __init__(self, task_id: str, db: DbOperators=None):
        self.task_id = task_id
        self.db = db

    def __call__(self, func):
        def wrapper(*args, **kwargs):
            # 初始化记录数据
            self.init_task()

            try:
                # 执行被装饰的函数
                result = func(*args, **kwargs)
            except Exception as e:
                self.task.exec_status = ETaskState.EXEC_FAILED.value
                self.result.check_detail = f"程序执行报错：{str(e)}"
                self.update_task()
                # 需要将异常抛出到上层
                raise e

            self.task.exec_status = ETaskState.EXEC_SUCCESS.value
            self.update_task()
            return result
        return wrapper

    def init_task(self):
        tasks = self.db.select(node_name="query_task_by_id",
                               params={"task_id": self.task_id},
                               dict_form=True)
        
        if not tasks:
            raise Exception(f"未查询到任务配置autotask_config！")
        self.task = AutoTaskConfig(**tasks[0])
        
        # 生成任务唯一标识
        self.task.exec_timestamp = DATE_CONST.timestamp("YYMMDDHHmmss")
        self.task.exec_status = ETaskState.EXECING.value

        # 初始化record记录
        self.record = AutoTaskRecord()
        self.record.task_id = self.task.task_id
        self.record.task_timestamp = self.task.exec_timestamp
        self.record.task_status = ETaskState.EXECING.value
        
        # 初始化result记录
        self.result = AutoTaskResult()
        self.result.task_id = self.task.task_id
        self.result.task_timestamp = self.task.exec_timestamp
    
        # 更新配置表状态
        columns = ["exec_status", "exec_timestamp", "update_time", "task_id"]
        self.db.execute(node_name="init_task_config", params=get_params(columns, asdict(self.task)))

        # 初始化记录表日志
        self.db.execute(node_name="insert_task_record", params=asdict(self.record))  
        
    def update_task(self):
        # config
        self.task.update_time = datetime.now()
        if self.task.exec_status == ETaskState.EXEC_SUCCESS.value:
            self.task.exec_nextdate = self.db.select("task_next_date", sql_format=asdict(self.task))[0][0]
        columns = ["exec_nextdate", "exec_status", "exec_timestamp", "update_time", "task_id"]
        self.db.execute(node_name="upt_task_config", params=get_params(columns, asdict(self.task)))

        # record 
        self.record.task_status = self.task.exec_status
        self.record.exec_endtime = datetime.now()
        self.record.exec_duration = round((self.record.exec_endtime - self.record.exec_starttime).total_seconds(), 0)
        self.record.update_time = datetime.now()
        columns = ["task_status", "exec_endtime", "exec_duration", "update_time", "task_id", "task_timestamp"]
        self.db.execute(node_name="upt_task_record", params=get_params(columns, asdict(self.record)))

        # result 
        if self.task.exec_status in (ETaskState.EXEC_FAILED.value, ETaskState.START_FAILED.value):
            self.result.check_date = datetime.now()
            self.db.execute(node_name="insert_task_result", params=asdict(self.result))
        elif self.task.exec_status == ETaskState.EXEC_SUCCESS.value:
            self.build_result()

    def build_result(self):
        """根据校验配置生成校验结果日志"""
        # 查询校验配置
        checks = self.db.select(node_name="query_task_check_config",
                                params={"task_id": self.task_id},
                                dict_form=True)
        
        if not checks:
            logger.warning(f"{self.task.task_name}任务未配置校验逻辑")
            return
        
        # 根据校验配置校验各项检查点
        db = DatabaseFactory.create_connect(EBase.WORK_TEST_KAFKAACT)

        for check_d in checks:
            check = AutoTaskCheckConfig(**check_d)

            # 初始化result
            result = AutoTaskResult()
            result.task_id = self.task.task_id
            result.task_timestamp = self.task.exec_timestamp
            result.check_itemid = check.check_itemid
            result.check_itemname = check.check_itemname
            result.check_remark = check.check_remark

            try:
                check_results = db.select(sql=check.check_sql, dict_form=True)
            except Exception as e:
                result.check_detail = f"稽核sql执行报错：{str(e)}"
                self.db.execute(node_name="insert_task_result", params=asdict(result))
                continue

            # 每个稽核sql正常应该只有一条执行结果
            if len(check_results) != 1:
                result.check_detail = "稽核sql生成结果不唯一"
                self.db.execute(node_name="insert_task_result", params=asdict(result))
                continue

            # 生成校验结果内容
            check_result = check_results[0]
            result.check_detail = safe_format(check.check_detail, check_result)

            # 根据配置公式校验结果是否正常
            result.check_result = '1'
            if check.check_threshold:
                for threshold in check.check_threshold.split('|'):
                    try:
                        result_key, operator_str, threshold_vale = threshold.split(':')
                        result_value = float(check_result.get(result_key))

                        if not getattr(operator, operator_str)(result_value, float(threshold_vale)):
                            result.check_result = '0'
                            break
                    except Exception as e:
                        result.check_detail = f"校验公式解析执行报错：{str(e)}"
                        break
                
            result.check_date = datetime.now()
            self.db.execute(node_name="insert_task_result", params=asdict(result))
