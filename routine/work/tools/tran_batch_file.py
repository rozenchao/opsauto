# 手工脚本添加项目路径到环境变量PATH
import os, sys
MODULE_PATH = os.path.abspath(os.path.join(os.path.split(os.path.realpath(__file__))[0],'..', '..', '..'))
sys.path.append(MODULE_PATH)

from routine.work.acct.unify import UnifyBatchTrans

task_id = input("请输入批次号：")
u  = UnifyBatchTrans(task_id)
u.deal()

