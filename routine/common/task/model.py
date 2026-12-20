import arrow
from dateutil import tz

from routine.common.base import BaseModel, DictObj
from routine.common.database import DbConnect
from routine.common.utils.public import str_format


class TaskModel(BaseModel):
    """任务model
    """
    def __init__(self, taskObj: DictObj) -> None:
        self.data = taskObj
    
    @property
    def name(self):
        return self.data.description

    @property
    def task_class(self):
        return self.data.taskClass

    @property
    def last_date(self):
        return self.data.lastDate

    @property
    def next_date(self):
        return self.data.nextDate
    
    @next_date.setter
    def next_date(self, value):
        self.data.nextDate = value

    @property
    def status(self):
        return self.data.status
    
    @property
    def interval(self):
        return self.data.interval
    
    @property
    def interval_type(self):
        return self.data.intervalType
    
    @property
    def serial_number(self):
        return self.data.serialNumber

    @property
    def message(self):
        return self.data.message

    @property
    def procs(self):
        return self.data.proc

    @property
    def excels(self):
        if self.data.excel is None:
            return None
        
        return [ExcelModel(excel) for excel in self.data.excel]
    
    @property
    def csvs(self):
        return self.data.csv
    
    @property
    def mails(self):
        if self.data.mail is None:
            return None
        
        return [MailModel(mail) for mail in self.data.mail]
    
    @property
    def new_next_data(self):
        """下次执行时间
        """
        while True:
            if self.interval_type == 'day':
                next_date_arrow = arrow.get(self.next_date, 'YYYY-MM-DD HH:mm:ss').replace(tzinfo=tz.tzlocal()).shift(days=int(self.interval))
            elif self.interval_type == 'month':
                sql = f"select to_char(add_months(to_date('{self.next_date}','yyyy-mm-dd hh24:mi:ss'),{self.interval}),'yyyy-mm-dd hh24:mi:ss') from dual"
                next_date_arrow = self.next_date_by_db(sql)
            elif self.interval_type == 'minute':
                next_date_arrow = arrow.get(self.next_date, 'YYYY-MM-DD HH:mm:ss').replace(tzinfo=tz.tzlocal()).shift(minutes=int(self.interval))
            elif self.interval_type == 'define':
                next_date_arrow = self.next_date_by_db(self.interval)
            else:
                raise Exception(f'未知的时间间隔类型：{self.interval_type}')

            # logger.debug(f'{next_date_arrow}, {type(next_date_arrow)}')
            self.next_date = next_date_arrow.format("YYYY-MM-DD HH:mm:ss")

            if next_date_arrow > arrow.now():
                break

        next_date_str = next_date_arrow.format('YYYY-MM-DD HH:mm:ss')
        return next_date_str
        
    @DbConnect()
    def next_date_by_db(self, sql, db=None):
        return arrow.get(db.select(sql)[0][0]).replace(tzinfo=tz.tzlocal())


class ExcelModel(BaseModel):
    def __init__(self, excelObj: DictObj) -> None:
        self.data = excelObj
    
    @property
    def template(self):
        return self.data.template
    
    @property
    def file_name(self):
        return str_format(self.data.fileName) if self.data.fileName is not None else None
    
    @property
    def sheets(self):
        return self.data.sheet
    
    @property
    def charts(self):
        if self.data.chart is None:
            return None
        
        return [ChartModel(chart) for chart in self.data.chart]


class ChartModel(BaseModel):
    def __init__(self, chartModel: DictObj) -> None:
        self._data = chartModel
    
    @property
    def index(self):
        if self._data.index is None:
            raise Exception("未配置sheet页索引！")
        return int(self._data.index)

    @property
    def cell(self):
        return self._data.cell
    
    @property
    def title(self):
        return self._data.title

    @property
    def title_y(self):
        return self._data.title_y

    @property
    def title_x(self):
        return self._data.title_x
    
    @property
    def width(self):
        return int(self._data.width) if self._data.width else 30
    
    @property
    def height(self):
        return int(self._data.height) if self._data.height else 10
    
    @property
    def data(self):
        if not self._data.data:
            raise Exception("未配置图表数据范围！")
        
        if len(self._data.data) != 1:
            raise Exception("图表数据范围配置有误!")

        return {
            "min_row": self._data.data[0].min_row, 
            "max_row": self._data.data[0].max_row,
            "min_col": self._data.data[0].min_col,
            "max_col": self._data.data[0].max_col
        }
    
    @property
    def categorie(self):
        if not self._data.categorie:
            raise Exception("未配置X轴数据范围！")
        
        if len(self._data.categorie) != 1:
            raise Exception("X轴数据范围配置有误!")

        return {
            "min_row": self._data.categorie[0].min_row, 
            "max_row": self._data.categorie[0].max_row,
            "min_col": self._data.categorie[0].min_col,
            "max_col": self._data.categorie[0].max_col
        }

    @property
    def y_min(self):
        return int(self._data.y_min) if self._data.y_min else 0
    
    @property
    def y_max(self):
        return int(self._data.y_max) if self._data.y_max else 0

class MailModel(BaseModel):
    def __init__(self, mailObj: DictObj) -> None:
        self.data = mailObj
    
    @property
    def subject(self):
        return str_format(self.data.subject) if self.data.subject is not None else None
    
    @property
    def to(self):
        return self.data.to
    
    @property
    def cc(self):
        return self.data.cc
    
    @property
    def call(self):
        return self.data.call
    
    @property
    def content(self):
        return str_format(self.data.content) if self.data.content is not None else None
    
    @content.setter
    def content(self, value):
        self.data.content = value

    @property
    def tables(self):
        return self.data.table
    
    @property
    def mail_file(self):
        return str_format(self.data.file) if self.data.file is not None else None
    
    @property
    def is_zip(self):
        return True if self.data.zip == '1' else False
    
    @property
    def is_pwd(self):
        return True if self.data.zippwd == '1' else False
    
    @property
    def zip_notice_number(self):
        return self.data.pwdNumber
    
    @property
    def zip_file(self):
        return str_format(self.data.zipFile) if self.data.zipFile is not None else None
    