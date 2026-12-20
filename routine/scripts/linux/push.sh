if [ $# -lt 2 ]
then
    echo "USAGE: work push 远程数据库 表名 [sql]"
    return 1
fi

WORK_HOME="/home/gbase/billing/user/zhaorz"

# 激活python虚拟环境
source ${WORK_HOME}/bin/action_env.sh work

# 启动程序
python ${WORK_HOME}/pyshell/work/routine/work/tools/migrate.py "push" "$@"