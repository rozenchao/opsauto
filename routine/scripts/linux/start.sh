WORK_HOME="/home/gbase/billing/user/zhaorz"

# 检查程序是否已经启动
process_cnt=`ps -ef | grep "start.py" | grep -v grep | wc -l`
if [ ${process_cnt} -ne 0 ] ; then
    echo "进程已经存在，不要重复启动！"
    return
fi

# 激活python虚拟环境
source ${WORK_HOME}/bin/action_env.sh work

# 启动程序
python ${WORK_HOME}/pyshell/work/routine/bin/start.py &

# 检查程序是否已经启动
process_cnt=`ps -ef | grep "start.py" | grep -v grep | wc -l`
if [ ${process_cnt} -ne 0 ] ; then
    echo "进程启动成功！"
    return
fi