#### 计划
打算有时间重构项目，把原来python2和python3的任务都集成到该项目中，并优化代码。

#### 项目配置
相关配置都在settings.py中

#### 使用方法
1. 在任务目录下timeTask新增任务实例，通过继承workNew下的RoutineWork定时任务管理类(可参考test/test.py，非必须)
  可在子类中编写相关的任务逻辑，需重写父类start函数(定时任务会调用start函数)，定时任务执行时只执行类下的start函数
  已封装的功能：
   - 连接Oracle、mysql、gbase数据库，执行语句、存储过程、批量数据导出
   - 连接oceanbase数据库，执行语句、存储过程、批量数据导出
   - 使用datax在不同数据源之间迁移数据
   - 和远程主机之间传输文件

2. 在TASK_XML_PATH目录下新增xml定时任务(可参考template.xml)，支持新建子目录。
   目前支持的功能如下：
   - 调用自定义的RoutineWork子类的start函数，即步骤1中新增的类
   - 定时执行，支持每几分钟、每几小时、每几天、自定义时间sql语句
   - 执行完毕后发送短信提醒执行结果
   - 配置执行存储过程，并校验返回结果
   - 配置生成excel，支持图表，需要提前配置模板，模板文件在EXCEL_TEMPLATE_PATH中
   - 配置生成csv
   - 配置发送邮件，支持将生成的excel/csv添加到附件，并支持无密码或带密码压缩附件，压缩密码通过短信发送
   - 支持邮件正文添加表格
   - 支持自定义邮件正文

3. 执行nohup python startTask.py &启动常驻进程(已启动)，扫描TASK_XML_PATH下配置文件执行配置的xml定时任务
  如果需要手动执行某一个任务，在任意目录下执行runtask xxx.xml即可

#### 目前存在的问题
1. 生成excel表格是根据模板生成的，如果生成的数据覆盖了模板中未编辑的单元格，华为邮箱会收不到邮件（其他邮件可以），原因未明。


#### 部署方法
1. 部署环境要求：python3.8.4
2. workNew包需要放在sys.path路径下
3. 新建任务目录，并在目录下配置settings.py文件，并进行个性化配置

#### 安装包列表
| 包名 | 版本号 |
|---------------|---------|
| asgiref       | 3.4.1   |
| bcrypt        | 3.2.0   |
| cffi          | 1.15.0  |
| cryptography  | 35.0.0  |
| cx-Oracle     | 8.2.1   |
| et-xmlfile    | 1.1.0   |
| JayDeBeApi    | 1.2.3   |
| JPype1        | 1.3.0   |
| openpyxl      | 3.0.9   |
| paramiko      | 2.8.0   |
| pycparser     | 2.20    |
| PyNaCl        | 1.4.0   |
| pytz          | 2021.3  |
| six           | 1.16.0  |
| sqlparse      | 0.4.2   |