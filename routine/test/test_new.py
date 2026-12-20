import os

# 测试yaml序列化
# from routine.common.serialize.yaml_serialize import YamlSerialize
# from routine.conf.settings import TASK_XML_PATH

# ys = YamlSerialize(os.path.join(TASK_XML_PATH, 'test.yaml'))
# print(ys.to_dict())
# ys.modify_node('lastDate', '2025-08-29 20:00:00')
# print(ys.to_dict())
# ys.save()

# from routine.common.task.task import TaskHandle
# from routine.conf.settings import TASK_XML_PATH

# th = TaskHandle(os.path.join(TASK_XML_PATH, 'test.yaml'), handle=True)
# th.run()

# from routine.common.database import DatabaseFactory
# from routine.conf.settings import EBase

# db = DatabaseFactory.create_connect(EBase.MYSQL)
# print(db.select("select * from users"))

import subprocess

try:
    result = subprocess.check_output(['python3'], stderr=subprocess.PIPE)
    print(result)
except subprocess.CalledProcessError as e:
    print(e.output)
