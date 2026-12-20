if [ $# -eq 0 ]
then
    echo "请输入要执行的命令及相关参数！"
    # echo "目前命令包含 start,stop,restart,run,running,list,pull,push"
    echo "1  start     启动项目"
    echo "2  stop      停止项目"
    echo "3  restart   重启项目"
    echo "4  run       根据xml配置执行任务"
    echo "5  running   查询正在执行的任务"
    echo "6  list      列出所有任务"
    echo "7  pull      从远程数据库向卡夫卡拉取数据,基于hwbilling用户"
    echo "8  push      从卡夫卡向远程数据库推送数据,基于hwbilling用户"
    echo "9  excel     导入导出excel文件,基于hwbilling用户"
    echo "10 gbase     在gbase67上执行sql"
    # echo "各命令使用方式请咨询管理员！"
    return 1
fi

command=$1

if [ ${command} != "run" ]
then
    echo "测试环境只支持run命令"
    return 1
fi

# 当前目录
command_path=$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")
command_shell="${command_path}/general.sh"

if [ ! -f ${command_shell} ]
then
        echo "脚本不存在！${command_shell}"
        return 1
fi

# 参数左移一位，将命令参数删除后传递给下一个脚本
# shift 1

# 执行命令
source ${command_shell} "$@"