import os
from pathlib import Path
import tarfile

import arrow
from dateutil import tz
from routine.common.base import BaseConfigTask
from routine.conf.settings import WORK_PATH, EXCEL_BUILD_PATH, SQL_LOAD_OUT_PATH
from routine.common.utils.public import DATE_CONST
from routine.common.logger import logger


class AutoBackup(BaseConfigTask):
    """备份项目数据"""
    def start(self):
        # 备份项目代码，每天处理一次
        project_backup = BackupData(
            source_dir=WORK_PATH,
            tar_name=os.path.join(WORK_PATH, "file", "data", "backup", f"project_{DATE_CONST.today}.tar.gz"),
            filter_names=["file", "lib", "logs", "test", "__pycache__", "windows"]
        )
        project_backup.backup_data()
        
        # 数据备份清理每月处理一次
        if DATE_CONST.this_day[-2:] == "15":
            # 备份清理excel目录
            excel_backup = BackupData(
                source_dir=EXCEL_BUILD_PATH,
                tar_name=os.path.join(EXCEL_BUILD_PATH, "backup", f"excel_{DATE_CONST.today}.tar.gz"),
                filter_names=["backup"],
                del_source=True,
                dont_del_dirs=["bm"],
                file_timestamp=arrow.get(f"{DATE_CONST.last_cycle}01").timestamp()
            )
            excel_backup.backup_data()

            # 备份清理data目录
            data_backup = BackupData(
                source_dir=SQL_LOAD_OUT_PATH,
                tar_name=os.path.join(SQL_LOAD_OUT_PATH, "backup", f"data_{DATE_CONST.today}.tar.gz"),
                filter_names=["backup", "ict_import", "jiqubill"],
                del_source=True,
                dont_del_dirs=["zquser"],
                file_timestamp=arrow.get(f"{DATE_CONST.last_cycle}01").timestamp()
            )
            data_backup.backup_data()
    

class BackupData:
    def __init__(self,
                 source_dir: str,
                 tar_name: str,
                 *,
                 filter_names: list=[],
                 del_source: bool=False,
                 dont_del_dirs: list=[],
                 file_timestamp=None) -> None:
        """将文件打成tar包并压缩

        Args:
            source_dir (str): 需打包文件目录
            tar_name (str): tar包名称(包含目录)
            filter_names (list, optional): 不需要打包的目录或文件. Defaults to [].
            del_source (bool, optional): 是否需要删除原始文件. Defaults to False. 注意del_source为True时，如果原始目录下的子目录中已经没有文件的，会将空的子目录删除.
            dont_del_dirs (list, optional): 不需要删除的原始目录，一般是配置目录. Defaults to [].
            file_timestamp (_type_, optional): 备份文件时间戳，只备份时间戳小于该时间的文件. Defaults to now.
        """
        # tar包文件列表
        self._tar_files = []
        # tar包子目录，如果子目录为空的话，在打tar包后进行删除
        self._tar_dirs = set()
        # 需要打包的路径
        self._source_dir = source_dir
        # tar名称
        self._tar_name = tar_name
        # 不需要打包的文件或目录名称
        self._filter_names = filter_names

        # 是否需要删除原文件
        self._del_source = del_source
        # 不需要删除的子目录(即使子目录为空)
        self._dont_del_dirs = dont_del_dirs
        # 文件备份时间戳，备份上个月1号之前的文件
        self._file_timestamp = file_timestamp if file_timestamp else arrow.now().timestamp()

        # 校验数据
        if not self._source_dir or self._source_dir.strip() in ('/', '\\'):
            raise Exception("打包路径不能是空或根目录！")

        if not self._tar_name.endswith(".tar.gz"):
            raise Exception("tar包文件请以.tar.gz结尾命名！")
    
    def _filter(self, tarinfo: tarfile.TarInfo):
        """过滤规则"""
        # 根据名称过滤目录及文件，不进行tar包，只需要写test3，但是所有的test3目录或文件都会过滤掉。
        if os.path.basename(tarinfo.name) in self._filter_names:
        # 这个必须跟路径全称一样，例如过滤test2目录下的test3，需要写成test2/test3
        # if tarinfo.name in self._filter_names:
            return None
    
        # 不判断目录的上次修改时间，直接返回，否则目录修改时间不满足条件(但是目录下文件时间满足条件)整个目录都不会清理
        if tarinfo.isdir():
            # 收集需要判断删除的子目录，并过滤掉不需要删除的子目录
            if tarinfo.name and not tarinfo.name in self._dont_del_dirs:
                logger.debug(tarinfo.name)
                # 判断是否为过滤子目录的子目录
                child_dir = Path(tarinfo.name).resolve()
                is_child_dir = False
                for dir_name in self._dont_del_dirs:
                    parent_dir = Path(dir_name).resolve()
                    try:
                        child_dir.relative_to(parent_dir)
                        is_child_dir = True
                        logger.debug(f"{tarinfo.name}是{dir_name}的子目录")
                        break
                    except ValueError:
                        continue

                if not is_child_dir:
                    self._tar_dirs.add(tarinfo.name)

            return tarinfo
                
        # 根据上次修改时间过滤需要打tar包的文件
        if tarinfo.mtime < self._file_timestamp:
            logger.debug(f"文件：{tarinfo.name}，上次修改时间：{arrow.get(tarinfo.mtime).to('Asia/Shanghai').format('YYYY-MM-DD HH:mm:ss')}")
            self._tar_files.append(tarinfo.name)
            return tarinfo

    def backup_data(self):
        """打tar包"""
        # tar包前先清空tar包文件列表
        self._tar_files.clear()
        self._tar_dirs.clear()

        logger.info(f"开始打包文件，打包目录：{self._source_dir}")
        logger.info(f"打包文件时间戳是：{arrow.get(self._file_timestamp).to('Asia/Shanghai').format('YYYY-MM-DD HH:mm:ss')}")

        # 避免tar包重复
        if os.path.exists(self._tar_name):
            os.remove(self._tar_name)

        # 打tar包
        with tarfile.open(self._tar_name, "w:gz") as tar:
            tar.add(self._source_dir, arcname="", filter=lambda x: self._filter(x))
        
        # 不需要删除原始文件，直接退出
        if not self._del_source:
            return
        
        logger.info("开始清理原始文件及目录")

        # 删除已经打tar包的文件
        for f in self._tar_files:
            p_f = os.path.join(self._source_dir, f)
            if os.path.exists(p_f):
                logger.info(f"删除文件：{p_f}") 
                os.remove(p_f)

        # 目录按深度排序，先删除最深的目录，才能删除外层目录
        sorted_tar_dirs = sorted(
            self._tar_dirs,
            key = lambda x: x.count(os.path.sep),
            reverse=True
        )

        logger.debug(f"{sorted_tar_dirs}")

        # 如果目录为空，则删除目录
        for d in sorted_tar_dirs:
            full_dir = os.path.join(self._source_dir, d)
            logger.debug(f"目录：{d}，是否为空：{not bool(os.listdir(full_dir))}")
            if os.path.exists(full_dir) and not os.listdir(full_dir):
                logger.info(f"目录为空，删除目录：{full_dir}")
                os.rmdir(full_dir)
