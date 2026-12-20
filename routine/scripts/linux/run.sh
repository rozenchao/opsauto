if [ $# -ne 1 ]
then
    echo "请输入需要执行的任务xml配置文件！"
    return 1
fi

xml=$1

WORK_HOME="/home/gbase/billing/user/zhaorz"

# 激活python虚拟环境
source ${WORK_HOME}/bin/action_env.sh work

# 启动程序
python ${WORK_HOME}/pyshell/test/routine/bin/exec.py "${xml}"