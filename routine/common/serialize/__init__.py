from routine.common.base import BaseSerialize
from routine.common.decorator import components
from routine.common.serialize.xml import XmlSerialize
from routine.common.serialize.yaml_serialize import YamlSerialize


class SerializeFactory:
    @staticmethod
    def create_serialize(file_name: str, type: str=None, **kwargs) -> BaseSerialize:
        """创建序列化对象解析配置文件

        Args:
            file_name (str): 文件名称
            type (str, optional): 文件类型. Defaults to None.
        """
        if type:
            serialize_type = type
        else:
            serialize_type = file_name.split('.')[-1]
        
        # 从全局组件变量中获取已注册的文件解析组件并实例化
        if serialize_type not in components.keys():
            raise Exception(f'未注册的配置文件解析组件：{serialize_type}')

        serialize = components.get(serialize_type)(file_name, **kwargs)
        
        return serialize