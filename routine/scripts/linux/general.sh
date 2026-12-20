##################################################
#  将所有命令集中到一个脚本中，方便维护
#  优化脚本，增加可移植性
##################################################

# 参数
command_type=$1

# 当前目录
CURR_DIR=$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")
# 个人目录
WORK_HOME=$(dirname $(dirname $(dirname $(dirname $(dirname ${CURR_DIR})))))
# echo ${WORK_HOME}

# 项目目录
PROJECT_HOME=$(dirname $(dirname $(dirname ${CURR_DIR})))
# echo ${PROJECT_HOME}

# 激活python虚拟环境
active_python="${WORK_HOME}/bin/active_env.sh"
if [ ! -f ${active_python} ]
then
        echo "python虚拟环境激活脚本不存在！${active_python}"
        return 1
fi
source ${active_python} work

if [ ${command_type} = "start" ] ; then
    # start 启动项目
    start_shell="${PROJECT_HOME}/routine/bin/start.py"

    # 检查程序是否已经启动
    process_cnt=`ps -ef | grep "${start_shell}" | grep -v grep | wc -l`
    if [ ${process_cnt} -ne 0 ] ; then
        echo "进程已经存在，不要重复启动！"
        return
    fi

    # 启动程序
    python ${start_shell} &

    # 检查程序是否已经启动
    process_cnt=`ps -ef | grep "${start_shell}" | grep -v grep | wc -l`
    if [ ${process_cnt} -ne 0 ] ; then
        echo "进程启动成功！"
        return
    fi
elif [ ${command_type} = "restart" ] ; then
    # restart 重启项目
    start_shell="${PROJECT_HOME}/routine/bin/start.py"

    # 检查程序是否已经启动
    process_cnt=`ps -ef | grep "${start_shell}" | grep -v grep | wc -l`
    if [ ${process_cnt} -ne 0 ] ; then
        # 生成stop文件
        touch ${PROJECT_HOME}/routine/conf/stop
        if [ $? -ne 0 ] ; then
            echo "生成stop文件失败！"
            return
        fi
        echo "stop文件生成成功，请等待程序停止！"

        while [ 1 ] 
        do
            process_cnt=`ps -ef | grep "${start_shell}" | grep -v grep | wc -l`
            if [ ${process_cnt} -eq 0 ] ; then
                echo "进程已经成功停止！"
                break
            fi
            echo "进程还在运行中，请等待..."
            sleep 10
        done   
    fi

    sleep 3
    # 启动
    python ${start_shell} &

    # 检查程序是否已经启动
    process_cnt=`ps -ef | grep "${start_shell}" | grep -v grep | wc -l`
    if [ ${process_cnt} -ne 0 ] ; then
        echo "进程启动成功！"
        return
    fi
elif [ ${command_type} = "stop" ] ; then
    # stop 停止项目
    start_shell="${PROJECT_HOME}/routine/bin/start.py"

    # 检查程序是否已经启动
    process_cnt=`ps -ef | grep "${start_shell}" | grep -v grep | wc -l`
    if [ ${process_cnt} -eq 0 ] ; then
        echo "进程不存在！"
        return
    fi

    # 生成stop文件
    touch ${PROJECT_HOME}/routine/conf/stop
    if [ $? -ne 0 ] ; then
        echo "生成stop文件失败！"
        return
    fi
    echo "stop文件生成成功，请等待程序停止！"

    while [ 1 ] 
    do
        process_cnt=`ps -ef | grep "${start_shell}" | grep -v grep | wc -l`
        if [ ${process_cnt} -eq 0 ] ; then
            echo "进程已经成功停止！"
            break
        fi
        echo "进程还在运行中，请等待..."
        sleep 10
    done
elif [ ${command_type} = "run" ] ; then
    # run 根据配置文件执行任务
    if [ $# -ne 2 ]
    then
        echo "请输入需要执行的任务xml配置文件！"
        return 1
    fi
    
    # 执行任务
    python ${PROJECT_HOME}/routine/bin/exec.py "${2}"
elif [ ${command_type} = "running" ] ; then
    # running 查询正在执行中的任务
    python ${PROJECT_HOME}/routine/bin/running.py
elif [ ${command_type} = "list" ] ; then
    # list 列举所有任务
    python ${PROJECT_HOME}/routine/bin/all.py
elif [ ${command_type} = "pull" ] ; then
    # pull 从远程数据库拉取数据
    if [ $# -lt 3 ]
    then
        echo "USAGE: work pull 远程数据库 表名 [sql]"
        return 1
    fi

    shift 1
    python ${PROJECT_HOME}/routine/work/tools/migrate.py "pull" "$@"
elif [ ${command_type} = "push" ] ; then
    # push 向远程数据库推送数据
    if [ $# -lt 3 ]
    then
        echo "USAGE: work push 远程数据库 表名 [sql]"
        return 1
    fi

    shift 1
    python ${PROJECT_HOME}/routine/work/tools/migrate.py "push" "$@"
elif [ ${command_type} = "excel" ] ; then
    # excel 从数据库导出或导入excel
    shift 1
    python ${PROJECT_HOME}/routine/bin/excel.py "$@"
elif [ ${command_type} = "gbase" ] ; then
    # gbase 在gbase67执行sql
    if [ $# -ne 2 ]
    then
        echo "USAGE: work gbase sql"
        return 1
    fi

    shift 1
    python ${PROJECT_HOME}/routine/work/tools/gbase.py "$@"
else
    echo "非法的参数，支持参数如下："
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
    return 1
fi