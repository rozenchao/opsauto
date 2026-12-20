WORK_HOME="/home/gbase/billing/user/zhaorz"

# 检查程序是否已经启动
process_cnt=`ps -ef | grep "start.py" | grep -v grep | wc -l`
if [ ${process_cnt} -eq 0 ] ; then
    echo "进程不存在！"
    return
fi

# 生成stop文件
touch ${WORK_HOME}/pyshell/work/routine/conf/stop
if [ $? -ne 0 ] ; then
    echo "生成stop文件失败！"
    return
fi

echo "stop文件生成成功，请等待程序停止！"

while [ 1 ] 
do
    process_cnt=`ps -ef | grep "start.py" | grep -v grep | wc -l`
    if [ ${process_cnt} -eq 0 ] ; then
        echo "进程已经成功停止！"
        break
    fi
    echo "进程还在运行中，请等待..."
    sleep 10
done