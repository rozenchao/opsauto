# -*- coding:utf-8 -*—

import os
import sys

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('USAGE:runtask 配置文件名字')
        exit(1)

    # 加载使用的模块
    MODULE_PATH = os.path.abspath(os.path.join(os.path.split(os.path.realpath(__file__))[0],'..','..'))
    sys.path.append(MODULE_PATH)
    from routine.common.task.task import TaskHandle
    from routine.conf.settings import TASK_XML_PATH

    # 处理任务
    xmlFile = sys.argv[1]
    t = TaskHandle(os.path.join(TASK_XML_PATH, xmlFile), handle=True) 
    t.run()
