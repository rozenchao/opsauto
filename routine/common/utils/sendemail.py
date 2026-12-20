"""邮件发送功能，使用定制模板
"""

import os
import smtplib
import socket
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from string import Template

from routine.common.decorator import timeout, proxy_lock
from routine.common.task.model import MailModel
# from routine.conf.settings import PROXY_IP, PROXY_PORT
# from routine.lib import socks


class Email:
    """邮件
    """
    def __init__(self) -> None:
        self.mail_mime = MIMEMultipart() 
        self.mail_to: list = []

    def set_content(self, mail_model: MailModel, 
                    mail_from: str, 
                    template: str,
                    table: str='') -> None:
        """配置邮件内容

        Args:
            mail_model (MailModel): 邮件配置信息
            mail_from (str): 邮件发送方
            template (str): 邮件模板文件(含路径)
            table (str, optional): 邮件正文表格html内容. Defaults to ''.
        """
        # 发送对象
        self.mail_to.extend(mail_model.to.split(',') if mail_model.to is not None else [])
        self.mail_to.extend(mail_model.cc.split(',') if mail_model.cc is not None else [])
        # 抄送发件人自己，可以避免垃圾邮件过滤报错
        self.mail_to.append(mail_from)

        # 邮件头
        self.mail_mime['From'] = mail_from
        self.mail_mime['Subject'] = mail_model.subject
        self.mail_mime['To'] = mail_model.to
        self.mail_mime['Cc'] = mail_model.cc

        # 邮件正文，以html模板形式进行生成
        template_key = {
            'titleName': mail_model.subject,
            'emailCall': mail_model.call,
            'emailContent': mail_model.content,
            'emailExcel': table,
        }
        template_content = open(template, 'r', encoding='utf-8').read()
        mail_content = Template(template_content).safe_substitute(template_key)
        self.mail_mime.attach(MIMEText(mail_content, 'html', 'utf-8'))

    def add_file(self, filename: str) -> None:
        """添加附件

        Args:
            filename (str): 附件名字(含路径)
        """
        # 将路径去掉做为邮件里显示的附件名称
        filename_mail = os.path.basename(filename)
        file_mime = MIMEText(open(filename, 'rb').read(), 'base64', 'utf-8')
        file_mime['Content-Type'] = 'application/octet-stream'
        file_mime.add_header('Content-Disposition','attachment', filename=('utf-8', '', filename_mail))
        self.mail_mime.attach(file_mime)


class EmailServer:
    """邮件服务器
    """
    def __init__(self, 
                 ip: str, 
                 port: int, 
                 user: str,
                 passwd: str,
                 use_proxy: bool = True) -> None:
        self.__ip = ip
        self.__port = port
        self.__user = user
        self.__passwd = passwd
        self.__use_proxy = use_proxy
        # if use_proxy:
        #     socks.setdefaultproxy(socks.PROXY_TYPE_HTTP, PROXY_IP, PROXY_PORT)
        #     socket.socket = socks.socksocket
    
    @proxy_lock(open_proxy=True)
    @timeout(120)
    def send_mail(self, email: Email):
        """发送邮件

        Args:
            email (Email): 邮件
        """
        try:
            smtp = smtplib.SMTP()
            smtp.connect(self.__ip, self.__port)
            login_status = smtp.login(self.__user, self.__passwd)
            if login_status[0] == 235:
                # from_addr = formataddr(['tst', self.__user])
                smtp.sendmail(self.__user, email.mail_to, email.mail_mime.as_string())
            else:
                raise Exception('登陆邮件服务器失败！')

            smtp.quit()
        except Exception as e:
            raise Exception(f'邮件发送失败:{str(e)}')


