# -*- coding:utf-8 -*-
import os
import sys


if __name__ == "__main__":
    # 添加项目路径，即当前文件所在目录的上一级目录
    MODULE_PATH = os.path.abspath(os.path.join(os.path.split(os.path.realpath(__file__))[0],'..','..'))
    sys.path.append(MODULE_PATH)

    from routine.common.task.task import TaskDispatch

    # 启动常驻进程
    t = TaskDispatch()
    t.list_task(running=True)
