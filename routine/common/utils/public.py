import gzip
import hashlib
import importlib
import os
import random
import re
import sys
from copy import deepcopy
from types import ModuleType
import subprocess

import arrow
from dateutil import tz


def leniter(iterVar):
    """ 计算迭代器长度 """
    if hasattr(iterVar, '__len__'):
        return len(iterVar)

    eleLen = 0
    for _ in iterVar:
        eleLen += 1
    return eleLen


def str_format(old: str) -> str:
    """将字符串中的特定日期字符替换成日期

    Args:
        old (str): 需要替换的字符串

    Returns:
        str: 替换后的字符串
    """
    now = arrow.now()

    format_conf = {
        'this_cycle': now.format('YYYYMM'),
        'last_cycle': now.shift(months=-1).format('YYYYMM'),
        'this_day': now.format('YYYYMMDD'),
        'last_day': now.shift(days=-1).format('YYYYMMDD'),
        'this_month': now.format('MM'),
        'last_month': now.shift(months=-1).format('MM'),
        'last_month2': now.shift(months=-2).format('MM'),
        'this_minute': now.format('YYYYMMDDHHmm'),
        'this_second': now.format('YYYYMMDDHHmmss')    
    }

    # 使用Template.safe_substitute，避免KeyError异常，这个使用时{}前需要加上$，如果使用这个，之前使用的配置都需要修改
    # new = Template(old).safe_substitute(**format_conf)
    
    # 自定义安全替换
    p = re.compile(r'[{](.*?)[}]', re.S)
    key_list = re.findall(p, old)
    
    # 将key_list转换成set进行去重，防止纯数字的占位多次替换
    for key in set(key_list):
        # 如果是纯数字，则会认为是按位替换变量。在该函数中不做替换。所以替换成{{数字}}，经过format之后会还原成{数字}
        if key.isdigit():
            old = old.replace(f"{{{key}}}", f"{{{{{key}}}}}")
            continue

        if key not in format_conf.keys():
            format_conf[key] = f"{{{key}}}"

    new = old.format(**format_conf)
    return new


def safe_format(old: str, use_format: dict) -> str:
    """安全format，可避免keyError异常

    Args:
        old (str): 需要替换的字符串
        use_format (dict): 替换使用的字典

    Returns:
        str: 替换后的字符串
    """

    new_format = deepcopy(use_format)

    # 自定义安全替换
    p = re.compile(r'[{](.*?)[}]', re.S)
    key_list = re.findall(p, old)
    for key in key_list:
        if key not in new_format.keys():
            new_format[key] = f"{{{key}}}"

    new = old.format(**new_format)
    return new


def zip_file(filenames: list, zip_name:str, need_passwd: bool=False) -> str:
    """压缩文件，由于模块zipfile无法给压缩包添加密码，使用系统命令zip进行压缩，
       密码是随机6位数字

    Args:
        filenames (list): 文件列表，文件名字包含路径
        zip_name (str): 压缩包名称(含路径)
        need_passwd (bool, optional): 是否添加密码. Defaults to False.

    Returns:
        str: 密码，无密码返回空字符串
    """
    passwd = ''
    if need_passwd:
        passwd = str(random.randint(100000, 999999))
    
    if sys.platform.find('win') >= 0:
        command = 'C:\"Program Files"\WinRAR\WinRAR.exe a -ep'
        if need_passwd:
            command += f' -p{passwd}'
    else:
        command = 'zip -rj'
        if need_passwd:
            command += f'P {passwd}'

    # 删除已经存在的压缩包，避免重复压缩
    if os.path.exists(zip_name):
        os.remove(zip_name)
    
    for filename in filenames:
        if not os.path.exists(filename):
            raise Exception(f'文件{filename!r}不存在！')
        
        command += f' {zip_name} {filename}'
        result_code = os.system(command)
        if result_code != 0:
            raise Exception(f"文件压缩失败！")
    
    return passwd


def gunzip_file(in_file: str, out_file: str):
    """将.gz文件解压缩

    Args:
        in_file (str): 解压文件(含路径)
        out_file (str): 解压后文件(含路径)
    """
    with gzip.open(in_file, 'rb') as inf:
        with open(out_file, 'wb') as outf:
            outf.write(inf.read())


def load_csharp_dll(path: str, namespace: str) -> ModuleType:
    """加载csharp开发的dll程序

    Args:
        path (str): dll程序(含路径)
        namespace (str): csharp命名空间
    """
    file_name = os.path.basename(path)
    file_path = os.path.dirname(path)
    # 加载dll
    sys.path.append(file_path)
    import clr
    clr.FindAssembly(file_name)
    clr.AddReference(namespace)
    # 导入命名空间
    lib = importlib.import_module(namespace)
    return lib


def md5(s):
    """md5加密"""
    # 创建md5对象
    hl = hashlib.md5()

    # Tips
    # 此处必须声明encode
    # 若写法为hl.update(str)  报错为： Unicode-objects must be encoded before hashing
    hl.update(s.encode(encoding='utf-8'))

    return hl.hexdigest()


def get_params(columns: list, old_params: dict) -> dict:
    """从字典过滤需要的数据"""
    return { key: old_params[key] for key in old_params.keys() if key in columns }


def check_command_exists(command: str):
    """检查命令是否存在"""
    try:
        subprocess.check_output(['which', command], stderr=subprocess.PIPE)
        return True
    except subprocess.CalledProcessError:
        return False


class DateConst:
    @property
    def last_cycle(self):
        now = arrow.now()
        return now.shift(months=-1).format('YYYYMM')

    @property
    def this_cycle(self):
        now = arrow.now()
        return now.format('YYYYMM')

    @property
    def this_month(self):
        now = arrow.now()
        return now.format('MM')

    @property
    def last_month(self):
        now = arrow.now()
        return now.shift(months=-1).format('MM')

    @property
    def now(self):
        now = arrow.now()
        return now.format("YYYYMMDDHHmmss")

    @property
    def now_format(self):
        now = arrow.now()
        return now.format("YYYY/MM/DD HH:mm:ss")

    @property
    def this_day(self):
        now = arrow.now()
        return now.format("YYYYMMDD")
    
    @property
    def yesterday(self):
        now = arrow.now()
        return now.shift(days=-1).format('YYYYMMDD')
    
    @property
    def tomorrow(self):
        now = arrow.now()
        return now.shift(days=1).format('YYYYMMDD')

    @property
    def this_hour(self):
        now = arrow.now()
        return now.format("HH")
    
    def add_months(self, months: int):
        now = arrow.now()
        return now.shift(months=months).format('YYYYMM') 

    def months_betwen(self, start_month, end_month, fmt="YYYYMM"):
        start = arrow.get(start_month, fmt)
        end = arrow.get(end_month, fmt)
        return (end.year - start.year) * 12 + (end.month - start.month)
    
    today = this_day

    def shift_minutes(self, minutes: int, fmt="YYYYMMDDHHmmss") -> str:
        now = arrow.now()
        return now.shift(minutes=minutes).format(fmt)

    def timestamp(self, fmt="YYYYMMDDHHmmss"):
        now = arrow.now()
        return now.format(fmt)

DATE_CONST = DateConst()


class DateShift:
    def __init__(self, day_id: str) -> None:
        self.day_id = day_id
    
    @property
    def last_day(self):
        return arrow.get(self.day_id, 'YYYYMMDD').replace(tzinfo=tz.tzlocal()).shift(days=-1).format('YYYYMMDD')