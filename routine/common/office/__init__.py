from routine.common.base import BaseExcel
from routine.common.decorator import components
from routine.common.office import excel


class ExcelFactory:
    @staticmethod
    def create_excel(file_name: str) -> BaseExcel:
        file_type = file_name.split('.')[-1]

        if file_type is None:
            raise Exception('无明确文件类型！')
        
        # 从全局组件变量中获取已注册的文件解析组件并实例化
        if file_type not in components.keys():
            raise Exception(f'未注册的配置excel解析组件：{file_type}')

        excel = components.get(file_type)(file_name)
        return excel