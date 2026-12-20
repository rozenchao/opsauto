import base64
import json
import os

from routine.common.base import BaseConfigTask
from routine.common.network import NetworkRequest
from routine.common.logger import logger
from routine.common.database import DbOperators
from routine.common.serialize import SerializeFactory
from routine.conf.settings import SQL_XML_PATH, EBase


class Sentence(BaseConfigTask, NetworkRequest):
    def __init__(self) -> None:

        self.url = "http://open.iciba.com/dsapi/"
        self.do = DbOperators(EBase.WORK_WK_KAFKAACT, 
                              SerializeFactory.create_serialize(os.path.join(SQL_XML_PATH, "service", "sentence.xml")))

        NetworkRequest.__init__(self, True)

    def start(self):
        # 下载每日一句话相关内容
        response = self.get(url=self.url, timeout=5)
        logger.info(f"每日一名接口请求响应编码：{self.state_code}")
        response_json = json.loads(response.text)

        logger.info(f"每日一名接口请求响应内容：{response_json['dateline']!r} {response_json['note']!r}")

        img_response = self.get(url=response_json["fenxiang_img"])
        img_base64 = base64.b64encode(img_response.content)

        # 更新数据库
        self.do.execute("delete_old", {"dateline": response_json["dateline"]})

        data = {
            "dateline": response_json["dateline"],
            "sid": response_json["sid"],
            "tts": response_json["tts"],
            "content": response_json["content"].replace('\xa0',''),
            "note": response_json["note"],
            "fenxiang_img": response_json["fenxiang_img"],
            "img_data": str(img_base64, "UTF-8")
        }
        self.do.execute("insert_new", data)

        # 删除历史数据
        self.do.execute("delete_history")

    
if __name__ == "__main__":
    s = Sentence()
    s.start()