import re
import threading
import time
from typing import DefaultDict
import paramiko
import errno
import os
from stat import S_ISDIR
from routine.common.decorator import proxy_lock
from routine.common.database import send_message
from routine.common.logger import logger


class FtpTool(object):

    @proxy_lock()
    def __init__(self, hostname, username, password, port=22):
        # 实例化Transport对象建立连接，并实例化sftp对象
        try:
            self.trans = paramiko.Transport((hostname, port))
            self.trans.connect(username=username, password=password)
            self.sftp = paramiko.SFTPClient.from_transport(self.trans)
        except Exception as e:
            raise Exception('连接主机报错：{}'.format(str(e)))

    def download_file(self, localFile, remoteFile):
        """
        从远程主机下载文件
        :param localFile: 本地路径+文件名
        :param remoteFile: 远程路径+文件名
        :return:
        """
        try:
            if not self.remote_exists(remoteFile):
                raise Exception('远程主机文件不存在！')
            self.sftp.get(remoteFile, localFile)
        except Exception as e:
            raise Exception(f'{remoteFile}文件下载报错，{str(e)}')

    def upload_file(self, localFile, remoteFile):
        """
        将文件上传到远程主机
        :param localFile: 本地路径+文件名
        :param remoteFile: 远程路径+文件名
        :return:
        """
        try:
            remotePath = os.path.split(remoteFile)[0]
            if not self.remote_exists(remotePath):
                raise Exception('远程主机目录不存在！')
            self.sftp.put(localFile, remoteFile)
        except Exception as e:
            raise Exception(f'{remoteFile}，{str(e)}')

    def upload_dir(self, local_dir, remote_dir):
        '''
        将本地目录上传到远程主机
        '''
        if not os.path.exists(local_dir):
            raise Exception(f'本地目录不存在，{local_dir}')

        if not self.remote_exists(remote_dir):
            raise Exception(f'远程主机目录不存在，{remote_dir}')

        # 遍历目录下所有子目录和文件
        for root, dirs, files in os.walk(local_dir):
            # 文件
            for filespath in files:
                local_file = os.path.join(root, filespath)
                # 去掉本地根目录，即本地子目录+文件名
                a = local_file.replace(local_dir, '').replace(
                    '\\', '/').lstrip('/')
                # 远程文件名全称
                remote_file = os.path.join(remote_dir, a)

                try:
                    self.sftp.put(local_file, remote_file)
                except Exception as e:
                    # self.sftp.mkdir(os.path.split(remote_file)[0])
                    # self.sftp.put(local_file, remote_file)
                    raise Exception(f'文件{local_file}上传报错，{str(e)}')
            # 目录
            for name in dirs:
                # 本地目录全称
                local_path = os.path.join(root, name)

                # 去掉本地根目录
                a = local_path.replace(local_dir, '').replace(
                    '\\', '/').lstrip('/')

                # 远程目录全称
                remote_path = os.path.join(remote_dir, a)
                try:
                    # 如果远程主机目录不存在，则在远程主机新建目录
                    if not self.remote_exists(remote_path):
                        self.sftp.mkdir(remote_path)
                except Exception as e:
                    raise Exception(f'创建远程目录{remote_path}报错，{str(e)}')

    def download_dir(self, localDir, remoteDir):
        if not os.path.exists(localDir):
            raise Exception(f'本地目录不存在，{localDir}')

        if not self.remote_exists(remoteDir):
            raise Exception(f'远程主机目录不存在，{remoteDir}')

        # 获取远程目录下文件结构
        remoteFileDict = self.get_files_from_remotedir(remoteDir)
        for remotePathName, fileList in remoteFileDict.items():

            sonPath = remotePathName.replace(remoteDir, '').replace(
                '\\', '/').lstrip('/')

            # 判断本地子目录是否存在，不存在则新建
            localPathName = os.path.join(localDir, sonPath)
            if not os.path.exists(localPathName):
                os.mkdir(localPathName)

            # 将目录下的文件下载到本地
            for fileName in fileList:
                localFile = os.path.join(localPathName, fileName)
                remoteFile = os.path.join(remotePathName, fileName)

                try:
                    self.sftp.get(remoteFile, localFile)
                except Exception as e:
                    raise Exception(f'文件{remoteFile}下载报错，{str(e)}')

    def remote_exists(self, remoteFile):
        '''判断远程主机文件或路径是否存在'''
        try:
            self.sftp.stat(remoteFile)
        except IOError as e:
            # 判断异常是否是No such file or directory，错误码可参考https://docs.python.org/3/library/errno.html
            if e.errno == errno.ENOENT:
                return False
        return True

    def get_files_from_remotedir(self, remoteDir):
        # fileList = list()
        fileDict = DefaultDict(list)

        files = self.sftp.listdir_attr(remoteDir)
        for f in files:
            # filename = os.path.join(remoteDir, f.filename)
            filename = f.filename
            # 如果是目录，则取目录下文件
            if S_ISDIR(f.st_mode):
                fileDict.update(self.get_files_from_remotedir(
                    os.path.join(remoteDir, f.filename)))
            else:
                fileDict[remoteDir].append(filename)

        return fileDict

    def close(self):
        self.trans.close()
        self.sftp.close()

    def __del__(self):
        self.close()

class FTrans:
    def __init__(self) -> None:
        self.name = ""
        # 远程主机
        self.remote_host = None
        # get文件或put文件
        self.action = "get"
        # 取文件规则及映射目录
        # {
        #     "file_re": "A(20)\d{4}(000)(.*)",
        #     "remote": "/billdata33/cbssbillfac/acctbillfac/0/test",
        #     "local": "/home/gbase/billing/user/zhaorz/pyshell/test/routine/file/data/ftrans/realbill/0",
        # }
        self.file_patterns: list[dict] = []
        # 文件最后修改时间满足时长，单位秒
        self.file_timestamp = 0
        # 是否删除源目录文件
        self.source_del = False
        # 报错告警号码
        self.number_list = []
        # 传输过程是否异常
        self.trans_error = False
        # 本次传输文件列表
        self.trans_files = []
        self.lock = threading.Lock()
    
    def run(self):
        # 校验配置参数
        self._check_params()
    
        # run
        tasks = []
        for index, file_pattern in enumerate(self.file_patterns):
            t = threading.Thread(target=self._run_thread, args=(index,file_pattern,))
            t.setName(f"{type(self).__name__}_{index}")
            tasks.append(t)
            t.start()
        
        # 阻塞
        for t in tasks:
            t.join()
        
        # 告警
        if self.trans_error and self.number_list:
            message = f"{self.name}出现异常，请及时核查！"
            send_message(self.number_list, message)
            raise Exception(message)
        
    def _check_params(self):
        if not self.name:
            raise Exception("未配置ftrans任务名称")

        if not self.remote_host:
            raise Exception("未配置远程主机！")

        if self.action not in ("get", "put"):
            raise Exception("非法的传输动作，目前只支持get/put！")

        if not self.file_patterns:
            raise Exception("未配置文件同步规则")
        
        for index, file_pattern in enumerate(self.file_patterns):
            if "file_re" not in file_pattern:
                raise Exception(f"{index}通道未配置文件同步规则file_re")

            if "remote" not in file_pattern:
                raise Exception(f"{index}通道未配置远程主机目录remote")

            if "local" not in file_pattern:
                raise Exception(f"{index}通道未配置本地主机目录local")
    
    def _run_thread(self, channel_no: int, file_pattern: dict) -> None:
        logger.info(f"{self.name}：通道{channel_no}开始运行")

        file_re = file_pattern.get("file_re")
        remote = file_pattern.get("remote")
        local = file_pattern.get("local")

        pattern = re.compile(file_re)

        client = None
        try:
            client = FtpTool(**self.remote_host)
            # 从远程接口目录获取文件并进行下载新账期的文件
            filelist = client.get_files_from_remotedir(remote)
            for filename in filelist[remote]:
                result = pattern.match(filename)
                # 匹配成功进行下载
                if result:
                    local_file = os.path.join(local, filename)
                    remote_file = os.path.join(remote, filename)
                    if self.action == "get":
                        # 如果本地主机已经存在则不处理
                        if os.path.exists(local_file):
                            continue
                        # 如果文件修改时间不满足配置的文件修改时长则不处理
                        if self.file_timestamp > 0 and time.time() - client.sftp.stat(remote_file).st_mtime < self.file_timestamp:
                            continue
                        
                        logger.info(f"{self.name}：通道{channel_no}下载文件{filename}")
                        client.download_file(local_file, remote_file)   
                        
                        with self.lock:
                            self.trans_files.append(local_file)

                        # 删除源文件
                        if self.source_del: 
                            client.sftp.remove(remote_file)
                    elif self.action == "put":
                        # 如果远程主机已经存在则不处理
                        if client.remote_exists(remote_file):
                            continue
                        # 如果文件修改时间不满足配置的文件修改时长则不处理
                        if self.file_timestamp > 0 and time.time() - os.path.getmtime(local_file) < self.file_timestamp:
                            continue

                        logger.info(f"{self.name}：通道{channel_no}上传文件{filename}")
                        client.upload_file(local_file, remote_file)

                        with self.lock:
                            self.trans_files.append(local_file)

                        # 删除源文件
                        if self.source_del:
                            os.remove(local_file)
            
            logger.info(f"{self.name}：通道{channel_no}运行完毕")
        except Exception as e:
            self.trans_error = True
            logger.error(f"{self.name}：通道{channel_no}报错：{str(e)}")
