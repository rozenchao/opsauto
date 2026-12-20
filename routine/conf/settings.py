# -*- coding:utf-8 -*-

import enum
import os

@enum.unique
class EBase(enum.Enum):
    """数据库实例枚举
    """
    WORK_WK_KAFKAACT = 0  # 默认连接,短信发送时也是连接的这个用户,不要修改
    MYSQL = 11  # mysql本地库
    OCEANBASE = 98  # oceanbase连接专用
    GBASE = 99  # gbase连接专用

# mysql oralce数据库配置
DATA_BASE_CONF = {
    EBase.WORK_WK_KAFKAACT: 
       {'user': 'user',
        'password': 'password',
        'dsn': 'ip:port/name',
        'base': 'name'},
    EBase.MYSQL: 
       {'user': 'test',
        'password': '123456',
        'host': '192.168.31.200',
        'port': 3306,
        'db': 'test',
        'type': 'mysql'},
    EBase.GBASE:
       {'user': 'user',
        'password': 'password',
        'dsn': 'ip',
        'port': 3306,
        'db': 'query',
        'type': 'gbase'},
    EBase.OCEANBASE:
       {'user': '',  # "用户@租户#集群"
        'password': 'password',
        'url': 'jdbc:oceanbase://ip:port/用户?rewriteBatchedStateme&useUnicode=true&characterEncoding=utf-8', # IP地址:端口/用户?
        'type': 'oceanbase'}
}

# 项目家目录，settings.py文件所在目录的一上级目录
WORK_PATH = os.path.abspath(os.path.join(os.path.split(os.path.realpath(__file__))[0],'..'))

# 日志路径
LOG_PATH = os.path.join(WORK_PATH, 'logs')
# 日志级别
LOG_LEVEL = 'debug'
#是否开启终端日志
LOG_STREAM = True

# excel模板目录
EXCEL_TEMPLATE_PATH = os.path.join(WORK_PATH, 'conf', 'excel')

# excel生成目录
EXCEL_BUILD_PATH = os.path.join(WORK_PATH, 'file', 'excel')

# 定时任务xml文件目录
TASK_XML_PATH = os.path.join(WORK_PATH, 'conf', 'xml')

# sql配置文件
SQL_XML_PATH = os.path.join(WORK_PATH, 'conf', 'sql')

# 邮件html模板路径
MAIL_TEMPLATE = os.path.join(WORK_PATH, 'conf', 'mail', 'mail_template.html')

# 数据文件导出目录
SQL_LOAD_OUT_PATH = os.path.join(WORK_PATH, 'file', 'data')

# 邮件发送邮箱相关配置
MAIL_CONFIG = {
    'user': '',  # 邮箱
    'passwd': 'passwd',
    'ip': '', # 邮件发送服务器真实IP地址，使用直连外网的电脑，通过ping smtp.epro.com.cn命令获取
    'port': 32
}

PROXY_IP = ''  # 代理
PROXY_PORT = 998

# 告警号码列表
MESSAGE_NUMBER_SELF = ['']

# datax家目录
DATAX_HOME = os.path.join(os.environ.get('WORK_HOME',WORK_PATH), 'datax')

