# 手工脚本添加项目路径到环境变量PATH
import os, sys
MODULE_PATH = os.path.abspath(os.path.join(os.path.split(os.path.realpath(__file__))[0],'..', '..', '..'))
sys.path.append(MODULE_PATH)

from routine.work.acct.unify import UnifyWeb

task_id = input("请输入任务编号：")
u  = UnifyWeb()
u.deal_by_id(task_id)

