WORK_HOME="/home/gbase/billing/user/zhaorz"


# 检查程序是否已经启动
process_cnt=`ps -ef | grep "start.py" | grep -v grep | wc -l`
if [ ${process_cnt} -ne 0 ] ; then
    # 停止
    source ${WORK_HOME}/pyshell/work/routine/scripts/linux/stop.sh
fi

sleep 3

# 启动
source ${WORK_HOME}/pyshell/work/routine/scripts/linux/start.sh

