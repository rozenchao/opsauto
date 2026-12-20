import os

import xlrd
import xlwt
from xlutils.copy import copy
import openpyxl
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils.cell import get_column_letter, coordinate_from_string, column_index_from_string
from openpyxl.chart import LineChart,Reference

from routine.common.base import BaseExcel
from routine.common.decorator import Component


@Component("xlsx")
class Xlsx(BaseExcel):
    def __init__(self, file_name) -> None:
        self.__file_name = file_name

        # 文件不存在则新建
        self.work_book = openpyxl.load_workbook(file_name) \
            if os.path.exists(file_name) else openpyxl.Workbook()

    def write_by_cell(self, sheet_index: int=0, cell: str='A1', data: list = []) -> None:
        """从指定单元格开始将数据写入sheet

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            start (str, optional): 开始单元格. Defaults to 'A1'.
            data (list, optional): 需要写的数据. Defaults to [].
        """
        if not data:
            return

        sheet = self.sheets[sheet_index]
        start_row = sheet[cell].row
        start_col = sheet[cell].column

        for row_num in range(len(data)):
            for col_num, value in enumerate(data[row_num]):
                write_value = '' if value is None else value
                write_cell = get_column_letter(start_col+col_num) + str(start_row+row_num)
                sheet[write_cell].value = write_value

    def read_sheet(self, sheet_index: int=0, title_ignore=True) -> list:
        """读取指定sheet页数据,如果标题(首行)为空的列,则整列数据不读取

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            title_ignore (bool, optional): 是否跑过标题行. Defaults to True.

        Returns:
            list: 数据列表
        """
        sheet = self.sheets[sheet_index]

        sheet_data_list = []
        title_bool_list = []
        for row_num, row in enumerate(sheet.rows):
            # 标题行处理
            if row_num == 0:
                # 保存所有列是否有标题
                title_bool_list = [False if cell.value is None else True for cell in row]
                if title_ignore:
                    continue

            row_data = []
            for col_num, cell in enumerate(row):
                if title_bool_list[col_num]:
                    row_data.append(str(cell.value) if cell.value is not None else '')

            # 如果该行全为空则不读取
            if any(row_data):
                sheet_data_list.append(row_data)

        return sheet_data_list

    def modify_sheet_name(self, sheet_index: int, name: str) -> None:
        """修改sheet页名称

        Args:
            sheet_index (int): sheet页索引
            name (str): 新名字
        """
        self.sheets[sheet_index].title = name

    def save(self, file_name: str='') -> None:
        """保存文件，只能执行一次，保存之后无法再修改或保存文件

        Args:
            file_name (str, optional): 要保存的文件名称（含路径），默认保存到打开的位置. Defaults to None.
        """
        if not file_name:
            self.work_book.save(self.__file_name)
        else:
            self.work_book.save(file_name)

    def add_sheet(self, sheet_name: str = '') -> None:
        """新增sheet页

        Args:
            sheet_name (str, optional): sheet页名称. Defaults to ''.
        """
        new_index = len(self.sheets) + 1
        new_name = sheet_name if sheet_name else f'Sheet{new_index}'
        self.work_book.create_sheet(title=new_name, index=new_index)

    def write_by_row(self, sheet_index: int = 0, data: list = []) -> None:
        """逐行向sheet页中写入数据，并根据数据的长度自动设置列宽

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            data (list, optional): 需要写入的数据. Defaults to [].
        """
        if not data:
            return
        
        sheet = self.sheets[sheet_index]

        # 初始化列宽
        width_list = [0 for _ in range(len(data[0]))]
        for row in data:
            try:
                sheet.append(row)
            except openpyxl.utils.exceptions.IllegalCharacterError:
                # 非法字符处理后重写
                new_row = [ 
                    ILLEGAL_CHARACTERS_RE.sub(r'', value) if isinstance(value, str) else value 
                    for value in row
                ]
                sheet.append(new_row)
        
            # 计算每列值的最大长度
            width_list = [
                len(str(value)) if len(str(value)) > width_list[index] else width_list[index] 
                for index, value in enumerate(row)
            ]

        # 根据计算的最大长度设置sheet列宽度
        for index, width in enumerate(width_list):
            col_letter = openpyxl.utils.get_column_letter(index+1)
            if width > 100:
                sheet.column_dimensions[col_letter].width = 100
            elif width > 10:
                sheet.column_dimensions[col_letter].width = width + 2

    @property
    def sheets(self):
        return self.work_book.worksheets

    @property
    def sheetnames(self):
        return self.work_book.sheetnames  

    def add_line_chart(self, 
                       sheet_index: int = 0, 
                       title: str = "", 
                       title_y: str = "y轴标题", 
                       title_x: str = "x轴标题", 
                       width: int = 30, 
                       height: int = 10, 
                       y_min: int = 0, 
                       y_max: int = 0, 
                       data: dict = {}, 
                       categorie: dict = {}, 
                       cell: str = "A1") -> None:
        sheet = self.sheets[sheet_index]

        # 初始化
        chart = LineChart()

        # 标题
        chart.title = title
        chart.y_axis.title = title_y
        chart.x_axis.title = title_x

        # 大小
        chart.width = width
        chart.height = height

        # 纵轴最小最大值  不设置会根据数据自动设置合理的最大最小值
        if y_min:
            chart.y_axis.scaling.min = y_min
        if y_max:
            chart.y_axis.scaling.max = y_max

        reference_data = Reference(worksheet=sheet, **data)
        reference_categorie = Reference(worksheet=sheet, **categorie)

        # 给折线图添加数据，数据源中有系列名称，系列名称来自列，第一列为系列名称
        chart.add_data(reference_data, from_rows=True, titles_from_data=True)
        chart.set_categories(reference_categorie)

        # 将曲线平滑
        for serie in chart.series:
            serie.smooth = True
            serie.marker.symbol = "circle"

        # 将图表放入sheet页的指定单元格
        sheet.add_chart(chart, cell) 

    def calculate_cell(self, row: int, col: int) -> str:
        """根据行、列计算单元格

        Args:
            row (int): 行数
            col (int): 列数

        Returns:
            str: 单元格
        """
        return get_column_letter(col+1) + str(row+1)
    
    def calculate_row_col(self, cell: str) -> list:
        """根据单元格计算行、列数

        Args:
            cell (str): 单元格

        Returns:
            list: 行、列数，(row, col)
        """
        str_col, row = coordinate_from_string(cell)
        col = column_index_from_string(str_col)
        return (row - 1, col - 1)


@Component("xls")
class Xls(BaseExcel):
    def __init__(self, file_name: str = None) -> None:
        self.__file_name = file_name

        if file_name and os.path.exists(file_name):
            # self.work_book = copy(xlrd.open_workbook(file_name, formatting_info=True))
            self.work_book_read = xlrd.open_workbook(file_name, formatting_info=True)
            self.work_book = copy(self.work_book_read)
        else:
            self.work_book = xlwt.Workbook()
            self.work_book.add_sheet("sheet1", cell_overwrite_ok=True)

    def write_by_cell(self, sheet_index: int = 0, cell: str = 'A1', data: list = []) -> None:
        """从指定单元格开始将数据写入sheet

        Args:
            sheet_index (int, optional): sheet页索引. Defaults to 0.
            start (str, optional): 开始单元格. Defaults to 'A1'.
            data (list, optional): 需要写的数据. Defaults to [].
        """
        if not data:
            return
        
        sheet = self.work_book.get_sheet(sheet_index)
        start_row, start_col = self.calculate_row_col(cell)

        for row_num in range(len(data)):
            for col_num, value in enumerate(data[row_num]):
                write_value = '' if value is None else value
                self.set_out_cell(sheet, start_row+row_num, start_col+col_num, str(write_value))

    def write_by_row(self, sheet_index: int = 0, data: list = []) -> None:
        return super().write_by_row(sheet_index, data)
    
    def read_sheet(self, sheet_index: int = 0, title_ignore=True) -> list:
        sheet = self.work_book_read.sheets()[sheet_index]

        sheet_data_list = []
        title_bool_list = []

        for row_num in range(sheet.nrows):
            # 标题行处理
            if row_num == 0:
                 # 保存所有列是否有标题
                title_bool_list = [False if not cell.value else True for cell in sheet.row(row_num)]
                if title_ignore:
                    continue

            row_data = []
            for col_num, cell in enumerate(sheet.row(row_num)):
                if title_bool_list[col_num]:
                    row_data.append(str(cell.value) if cell.value is not None else '')

            # 如果该行全为空则不读取
            if any(row_data):
                sheet_data_list.append(row_data)

        return sheet_data_list
    
    def modify_sheet_name(self, sheet_index: int, name: str) -> None:
        sheet = self.work_book.get_sheet(sheet_index)
        sheet.set_name(name)
    
    def add_sheet(self, sheet_name: str = '') -> None:
        return super().add_sheet(sheet_name)
    
    def add_line_chart(self, sheet_index: int = 0, title: str = "", title_y: str = "y轴标题", title_x: str = "x轴标题", width: int = 30, height: int = 10, y_min: int = 0, y_max: int = 0, data: dict = {}, categorie: dict = {}, cell: str = "A1") -> None:
        return super().add_line_chart(sheet_index, title, title_y, title_x, width, height, y_min, y_max, data, categorie, cell)

    def save(self, file_name: str = '') -> None:
        """保存文件，只能执行一次，保存之后无法再修改或保存文件

        Args:
            file_name (str, optional): 要保存的文件名称（含路径），默认保存到打开的位置. Defaults to None.
        """
        if not file_name:
            self.work_book.save(self.__file_name)
        else:
            self.work_book.save(file_name)

    def calculate_cell(self, row: int, col: int) -> str:
        """根据行、列计算单元格

        Args:
            row (int): 行数
            col (int): 列数

        Returns:
            str: 单元格
        """
        return xlwt.Utils.rowcol_to_cell(row, col)
    
    def calculate_row_col(self, cell: str) -> list:
        """根据单元格计算行、列数

        Args:
            cell (str): 单元格

        Returns:
            list: 行、列数，(row, col)
        """
        return xlwt.Utils.cell_to_rowcol2(cell)

    def set_out_cell(self, outSheet, row, col, value):
        """ Change cell value without changing formatting. """

        def _getOutCell(outSheet, colIndex, rowIndex):
            """ HACK: Extract the internal xlwt cell representation. """
            row = outSheet._Worksheet__rows.get(rowIndex)
            if not row: return None

            cell = row._Row__cells.get(colIndex)
            return cell

		# HACK to retain cell style.
        previousCell = _getOutCell(outSheet, col, row)
        # END HACK, PART I

        outSheet.write(row, col, value)

		# HACK, PART II
        if previousCell:
            newCell = _getOutCell(outSheet, col, row)
            if newCell:
                newCell.xf_idx = previousCell.xf_idx
			# END HACK


if __name__ == '__main__':
    from routine.conf.settings import EXCEL_BUILD_PATH
    # x = Xlsx(os.path.join(EXCEL_BUILD_PATH, '测试-20230906.xls'))
    # print(x.calculate_row_col("B12"))
    # print(x.calculate_cell(11, 1))
    # print(x.read_sheet(title_ignore=False))
    # print(x.sheets[1])
    # x.write_by_cell(0, 'A2', [[1]])
    # x.save()
    # x.add_sheet()
    # print(len(x.sheets))
    # x.save()
    x = Xls(os.path.join(EXCEL_BUILD_PATH, '测试-20230907.xls'))
    print(x.calculate_cell(11, 1))
    # print(x.calculate_row_col("B12"))
    # # x.modify_sheet_name(0, "测试")
    # x.write_by_cell(0, data=[["测试1","测试2","测试3"], ["123", "321", "333"]])
    # x.save()