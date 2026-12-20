import datetime
import json
import requests
from routine.common.decorator import singleton
from routine.conf.settings import PROXY


class NetworkRequest:
    def __init__(self, use_proxy: bool=False) -> None:

        # 请求头
        self.headers = {
            'content-type': "application/json; charset=UTF-8",
            'Accept': 'application/json; charset=UTF-8',
            'Accept-Encoding': '',
        }

        self.use_proxy = use_proxy

        # 代理设置
        if use_proxy:
            self.proxies = {
                'http': PROXY,
                'https': PROXY
            }
        else:
            self.proxies = None
        
        # 响应
        self._response = None
    
    def get(self, url, **kwargs) -> requests.Response:
        self._response = requests.get(url=url, headers=self.headers, proxies=self.proxies, **kwargs)
        return self._response
    
    def post(self, url, **kwargs) -> requests.Response:
        self._response = requests.post(url=url, headers=self.headers, proxies=self.proxies, **kwargs)
        return self._response

    def parse_cookies(self, cookies_s: str) -> dict:
        # cookie_jar = SimpleCookie()
        # cookie_jar.load(cookies_s)
        # # cookies_dict = {name: morsel.value for name, morsel in cookie_jar.items()}

        # # 处理带有特殊字符的键值对
        # cookies_dict = {}
        # for name, morsel in cookie_jar.items():
        #     # 对键和值都进行URL解码
        #     decoded_name = unquote(name)
        #     decoded_value = unquote(morsel.value)
        #     cookies_dict[decoded_name] = decoded_value

        cookies_dict = {}
        for cookie_s in cookies_s.split(';'):
            cookie_l = cookie_s.split('=')
            cookies_dict[cookie_l[0].strip()] = '='.join(cookie_l[1:]).strip('"') if len(cookie_l) > 2 else cookie_l[1]
        return cookies_dict

    @property
    def state_code(self):
        """请求响应编码
        """
        if not self._response:
            return 500

        return self._response.status_code
    
    @property
    def response_text(self):
        """请求响应信息
        """
        if not self._response:
            return {}

        return json.loads(self._response.text)


@singleton
class WeChat(NetworkRequest):
    """企业微信"""
    def __init__(self) -> None:
        # 企业ID
        self.corpid = "wwe7fbaf4cbf1b9806"

        # 密钥
        self.secret = {
            1000002: "ks5flrtXRbFXAYL2Z_qVTcMkO2rUQJCbMvdPPH5K8q0"
        }

        # token获取
        self.token_time_interval = 7000
        self.token_timestamp = datetime.datetime.strptime("2000-01-01", "%Y-%m-%d")
        self.token = None

        super().__init__(use_proxy=True)

    def gettoken(self, agentid: int):
        """获取应用token"""
        interval = (datetime.datetime.now() - self.token_timestamp).total_seconds()
        if interval < self.token_time_interval:
            return self.token

        url = "https://qyapi.weixin.qq.com/cgi-bin/gettoken?"
        data = {
            "corpid": self.corpid,
            "corpsecret": self.secret[agentid],
        }
        
        response = self.get(url=url, params=data)
        if self.state_code != 200:
            raise Exception(f"微信公众号获取token报错：{response.text}")
        
        if self.response_text["errcode"] != 0:
            raise Exception(f"微信公众号获取token报错：{self.response_text['errmsg']}")
        
        return self.response_text["access_token"]
    
    def send_msg(self, touser: str, agentid: int, msg: str):
        """发送消息"""
        data = {
            "touser": touser,
            "msgtype": "text",
            "agentid": agentid,
            "text": {
                "content": msg
            }
        }

        token = self.gettoken(agentid)

        url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={token}"
        self.post(url, json=data)
        print(self.response_text)
