from routine.common.logger import logger
from routine.conf.settings import HOST_INFO
from routine.common.decorator import proxy_lock
import paramiko


class SSH(object):
    @proxy_lock()
    def __init__(self, hostname, username, password, port=22) -> None:
        try:
            self.client=paramiko.SSHClient()
            #目的是接受不在本地Known_host文件下的主机。
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy()) 
            self.client.connect(hostname=hostname, port=port, username=username, password=password,timeout=90)
            logger.debug(f"{hostname}连接成功!")
        except Exception as e:
            raise Exception(f'连接主机报错：{str(e)}')

    def exec_command(self, command) -> list:
        """远程主机执行命令
        Args:
            command (str): 需要执行命令
        """
        stdin,stdout,stderr = self.client.exec_command(command)
        # stdout只能read一次, 再read就是空了,所以打印的时候不能read
        # logger.debug(f'stdin:{stdin},stdout:{stdout},stderr:{stderr}')
        # print stdout.read()  # .decode('gb2312', 'ignore')
        result_info = stdout.read().decode('UTF-8').strip()
        err_info = stderr.read().decode('UTF-8').strip()
        logger.debug(f"out: {result_info}, err: {err_info}")
            
        return result_info, err_info
        
    def __del__(self):
        self.client.close()

if __name__ == '__main__':
    host = HOST_INFO['gbase']
    command = 'source ~/.bash_profile; date;'
    s = SSH(**host)
    s.execCommand(command)