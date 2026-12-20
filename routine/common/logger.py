# -*- coding:utf-8 -*-

from routine.conf.settings import LOG_PATH, LOG_LEVEL, LOG_STREAM
import logging
from logging import handlers
import os


#日志的设置
class Logger(object):
    level_relations = {
        "debug": logging.DEBUG,
        "info": logging.INFO,
        "warning": logging.WARNING,
        "error": logging.ERROR,
        "critical": logging.CRITICAL
    }
 
    def __init__(self, filename="task.log", level="info", when="MIDNIGHT", backupCount=60, fmt="%(asctime)s-%(filename)15s[line:%(lineno)4d]-%(levelname)7s: %(message)s"):
        # self.label = label
        format_str = logging.Formatter(fmt)
        streamHandler = logging.StreamHandler()
        streamHandler.setFormatter(format_str)
        # log_dir=os.path.join(os.path.dirname(os.path.dirname(__file__)),"Mtlogs")
        # today = time.strftime('%Y%m%d', time.localtime(time.time()))
        # full_path=os.path.join(log_dir,today)
        if not os.path.exists(LOG_PATH):
            # os.makedirs(full_path)
            raise Exception(f'日志目录不存在：{LOG_PATH}')
        log_path=os.path.join(LOG_PATH,filename)
        fileHandler = handlers.TimedRotatingFileHandler(filename=log_path, when=when, backupCount=backupCount, encoding="utf-8")
        fileHandler.setFormatter(format_str)
        self.logger = logging.getLogger(log_path)
        self.logger.setLevel(self.level_relations.get(level))
        # 是否开启终端日志
        if LOG_STREAM:
            self.logger.addHandler(streamHandler)
        self.logger.addHandler(fileHandler)

logger = Logger(level=LOG_LEVEL, when="MIDNIGHT").logger