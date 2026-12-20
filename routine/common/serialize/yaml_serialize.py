import os
import yaml

from routine.common.base import BaseModel, BaseSerialize, DictObj
from routine.common.task.model import TaskModel
from routine.common.logger import logger
from routine.common.decorator import Component


@Component("yaml")
class YamlSerialize(BaseSerialize):
    def __init__(self, filename: str, read_only: bool=False, encdoing: str='utf-8'):
        self._filename = filename
        self._read_only = read_only
        self._endcoding = encdoing
        self._file_symbol = os.path.split(self._filename)[-1]
        
        with open(self._filename, 'r', encoding=self._endcoding) as f:
            self._file_content = yaml.load(f, Loader=yaml.FullLoader)
    
    def to_dict(self) -> dict:
        return self._file_content
    
    def to_object(self) -> dict:
        return DictObj(self.to_dict())
    
    def to_model(self) -> BaseModel:
        return TaskModel(self.to_object())
    
    def modify_node(self, key: str, value: str) -> bool:
        if self._read_only:
            return False
        
        for _key, _value in self._file_content.items():
            if _key == key:
                logger.debug(f'[{self._file_symbol}] {key}:{_value}->{value}')
                self._file_content[_key] = value
                return True
        return False
    
    def save(self):
        """保存yaml文件"""
        if self._read_only:
            return
        
        with open(self._filename, 'w', encoding=self._endcoding) as f:
            # sort_keys=false 不排序  allow_unicode=True 支持中文
            yaml.dump(self._file_content, f, sort_keys=False, allow_unicode=True)
                

