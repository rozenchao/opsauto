from abc import ABCMeta, abstractmethod


class DictObj(object):
    """将字典序列化成类对象"""
    def __init__(self, d: dict):
        for key, value in d.items():
            if isinstance(value, (list, tuple)):
                setattr(self, key, [DictObj(x) if isinstance(x, dict) else x for x in value])
            else:
                setattr(self, key, DictObj(value) if isinstance(value, dict) else value)

    def __getattr__(self, name):
        """属性不存在，返回None
        """
        return None


class BaseModel(metaclass=ABCMeta):
    """model类
    """
    pass


class BaseSerialize(metaclass=ABCMeta):
    """任务配置文件序列化类
    """

    file_content: any # type: ignore

    @abstractmethod
    def to_dict(self) -> dict:
        """遍历配置文件所有节点信息，将信息存入在字典中{key:value,key1:value1,key2:[{},{}]}

        Returns:
            dict: 配置文件内容的字典
        """
        pass

    @abstractmethod
    def to_object(self) -> DictObj:
        """将配置信息转换成对象

        Returns:
            DictObj: 配置文件内容的类对象
        """
        pass

    @abstractmethod
    def to_model(self) -> BaseModel:
        """将配置信息转换成model对象

        Returns:
            Model: 配置文件内容的model对象
        """
        pass

    @abstractmethod
    def modify_node(self, key: str, value: str) -> bool:
        """修改配置文件的节点

        Args:
            key (str): 节点key
            value (str): 修改后的值

        Returns:
            bool: 是否修改成功
        """
        pass


class BaseConfigTask(metaclass=ABCMeta):
    """配置任务基类
    """
    @abstractmethod
    def start(self):
        pass


class BaseStatus(metaclass=ABCMeta):
    """任务执行状态

    Args:
        metaclass (_type_, optional): _description_. Defaults to ABCMeta.
    """
    @abstractmethod
    def exec(self, serialize: BaseSerialize) -> any: # type: ignore
        pass


class BaseExcel(metaclass=ABCMeta):
    """excel基类
    """
    @abstractmethod
    def write_by_cell(self, sheet_index: int=0, cell: str='A1', data: list = []) -> None:
        """从指定单元格开始将数据写入sheet

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            cell (str, optional): 开始单元格. Defaults to 'A1'.
            data (list, optional): 需要写的数据. Defaults to [].
        """
        pass

    @abstractmethod
    def read_sheet(self, sheet_index: int=0, title_ignore=True) -> list:
        """读取指定sheet页数据

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            title_ignore (bool, optional): 是否跑过标题行. Defaults to True.

        Returns:
            list: 数据列表
        """
        pass

    @abstractmethod
    def modify_sheet_name(self, sheet_index: int, name: str) -> None:
        """修改sheet页名称

        Args:
            sheet_index (int): sheet页索引
            name (str): 新名字
        """
        pass

    @abstractmethod
    def save(self, file_name: str='') -> None:
        """保存文件

        Args:
            file_name (str, optional): 文件名称，默认保存到打开的位置. Defaults to None.
        """
        pass

    @abstractmethod
    def add_sheet(self, sheet_name: str='') -> None:
        """新增sheet页

        Args:
            sheet_name (str, optional): sheet页名称. Defaults to ''.
        """
        pass

    @abstractmethod
    def write_by_row(self, sheet_index: int=0, data: list=[]) -> None:
        """逐行向sheet页中写入数据

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            data (list, optional): 需要写入的数据. Defaults to [].
        """
        pass

    @abstractmethod
    def add_line_chart(self, 
                       sheet_index: int=0, 
                       title: str="", 
                       title_y: str="y轴标题",
                       title_x: str="x轴标题",
                       width: int=30,
                       height: int=10,
                       y_min: int=0,
                       y_max: int=0,
                       data: dict={},
                       categorie: dict={},
                       cell: str="A1") -> None:
        """添加折线图

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            title (str, optional): 折线图标题. Defaults to "".
            title_y (str, optional): y轴标题. Defaults to "y轴标题".
            title_x (str, optional): x轴标题. Defaults to "x轴标题".
            width (int, optional): 图宽度. Defaults to 30.
            height (int, optional): 图高度. Defaults to 10.
            y_min (int, optional): 纵轴最小值. Defaults to 0.
            y_max (int, optional): 纵轴最大值. Defaults to 0.
            data (list, optional): 图表数据范围，[{'min_row':2,'max_row':3,'min_col':2,'max_col':33}]. Defaults to [].
            categorie (list, optional): x轴数据范围. Defaults to [].
            cell (str, optional): 图表生成位置. Defaults to "A1".
        """
        pass

    @property
    def sheets(self):
        pass

    @property
    def sheetnames(self):
        pass

    @abstractmethod
    def calculate_cell(self, row: int, col: int) -> str:
        """根据行、列计算单元格

        Args:
            row (int): 行数
            col (int): 列数

        Returns:
            str: 单元格
        """
        pass

    @abstractmethod
    def calculate_row_col(self, cell: str) -> list:
        """根据单元格计算行、列数

        Args:
            cell (str): 单元格

        Returns:
            list: 行、列数，(row, col)
        """
        pass
