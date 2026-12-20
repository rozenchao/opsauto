import os
from xml.etree import ElementTree

from routine.common.logger import logger
from routine.common.base import BaseSerialize
from routine.common.task.model import TaskModel
from routine.common.base import DictObj
from routine.common.utils.public import leniter
from routine.common.decorator import Component


@Component('xml')
class XmlSerialize(BaseSerialize):
    def __init__(self, file_name: str, read_only: bool=False) -> None:
        """
        Args:
            file_name (str): xml文件(包含路径)
            read_only(bool): 是否只读，默认False
        """
        if not os.path.exists(file_name):
            raise FileNotFoundError
        
        self.file_name = file_name
        self.read_only = read_only
        self.file_symbol = os.path.split(self.file_name)[-1]
        # 解析xml文件获取ElementTree
        self.element_tree = ElementTree.parse(file_name)
        self.file_content = self.element_tree.getroot()
        # 解析xml所有节点
        # self.task_info = self.to_dict(self.root_node)
    
    def to_dict(self) -> dict:
        return self.to_dict_repeat(self.file_content)

    def to_dict_repeat(self, root: any) -> dict:
        info = {}
        for son_node in root:
            if leniter(son_node.iter()) == 1:
                info[son_node.tag] = son_node.text
            else:
                if son_node.tag not in info.keys():
                    info[son_node.tag] = []
                info[son_node.tag].append(self.to_dict_repeat(son_node))
        return info   

    def to_object(self) -> DictObj:
        return DictObj(self.to_dict())
    
    def to_model(self) -> TaskModel:
        return TaskModel(self.to_object())
    
    def modify_node(self, key: str, value: str) -> bool:
        if self.read_only:
            return False

        for son_node in self.file_content:
            if son_node.tag == key:
                old_text = son_node.text if son_node.text is not None else 'None'
                logger.debug(f'[{self.file_symbol}] {key}:{old_text}->{value}')
                son_node.text = value
                return True
        return False

    def save(self):
        """将xml信息保存到文件
        """
        if self.read_only:
            return
        
        self.element_tree.write(self.file_name, 
                                xml_declaration=True,
                                encoding='utf-8',
                                method='xml')

    def print_tree(self):
        """将xml树打印到终端，测试使用
        """
        ElementTree.dump(self.element_tree)