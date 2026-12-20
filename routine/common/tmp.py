# streaming_oceanbase_client.py
import os
import uuid
import threading
import queue
import time
from multiprocessing import Process, Queue
from typing import Any, Optional, Iterator, List, Tuple
import jaydebeapi
from DBUtils.PooledDB import PooledDB


# ==============================
# 子进程内：数据库执行逻辑
# ==============================

def _create_connection_func(conf):
    def connect():
        jdbc_class = 'com.alipay.oceanbase.jdbc.Driver'
        url = conf['url']
        user = conf['user']
        pwd = conf['password']
        jar_path = conf.get('jar_path', os.path.join(os.getcwd(), "lib/oceanbase-client-1.1.10.jar"))
        conn = jaydebeapi.connect(jdbc_class, url, [user, pwd], jar_path)
        conn.jconn.setAutoCommit(False)
        return conn
    return connect


def _execute_task(pool, task, result_queue, chunk_size=1000):
    """执行单个任务（普通或流式）"""
    task_id = task['task_id']
    sql = task['sql']
    is_streaming = task.get('streaming', False)

    try:
        with pool.connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql)

            if not is_streaming:
                # 普通任务：一次性返回所有结果
                data = cursor.fetchall()
                conn.commit()
                result_queue.put((task_id, 'ok', data))
            else:
                # 流式任务：分块发送
                count = 0
                rows = []
                while True:
                    row = cursor.fetchone()
                    if row is None:
                        break
                    rows.append(row)
                    count += 1
                    if len(rows) >= chunk_size:
                        result_queue.put((task_id, 'chunk', rows))
                        rows = []
                if rows:
                    result_queue.put((task_id, 'chunk', rows))
                result_queue.put((task_id, 'done', None))
                conn.commit()

    except Exception as e:
        result_queue.put((task_id, 'error', str(e)))


def _worker_process(task_queue, result_queue, db_config, max_workers=10, chunk_size=1000):
    """子进程入口：多线程并发执行任务"""
    pool = PooledDB(
        creator=_create_connection_func(db_config),
        maxconnections=max_workers,
        mincached=2,
        maxcached=max_workers,
        blocking=True,
        ping=1,
        maxusage=50,
        reset=True,
    )

    local_task_queue = queue.Queue(maxsize=max_workers * 2)
    shutdown = threading.Event()

    def feeder():
        while not shutdown.is_set():
            try:
                task = task_queue.get(timeout=1)
                if task is None:
                    shutdown.set()
                    break
                local_task_queue.put(task)
            except queue.Empty:
                continue

    feeder_thread = threading.Thread(target=feeder, daemon=True)
    feeder_thread.start()

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        while not shutdown.is_set():
            try:
                task = local_task_queue.get(timeout=0.5)
                future = executor.submit(_execute_task, pool, task, result_queue, chunk_size)

                def done_cb(fut):
                    if fut.exception():
                        # 极端兜底（正常不会触发）
                        result_queue.put(('unknown', 'error', f'Executor crash: {fut.exception()}'))
                future.add_done_callback(done_cb)
            except queue.Empty:
                continue

    pool.close()


# ==============================
# 主进程：客户端封装
# ==============================

class _FutureResult:
    def __init__(self):
        self.event = threading.Event()
        self.result = None  # (status, data)

    def set_result(self, status, data):
        self.result = (status, data)
        self.event.set()


class StreamingResult:
    def __init__(self, client: 'StreamingOceanBaseClient', task_id: str):
        self._client = client
        self._task_id = task_id
        self._buffer: List[Any] = []
        self._done = False
        self._error: Optional[str] = None

    def __iter__(self) -> Iterator[Any]:
        return self

    def __next__(self) -> Any:
        if self._error:
            raise RuntimeError(f"Stream failed: {self._error}")

        if self._buffer:
            return self._buffer.pop(0)

        if self._done:
            raise StopIteration

        # 等待下一条消息
        msg_type, data = self._client._wait_for_stream_message(self._task_id)
        if msg_type == 'chunk':
            self._buffer = data
            return self._buffer.pop(0)
        elif msg_type == 'done':
            self._done = True
            raise StopIteration
        elif msg_type == 'error':
            self._error = data
            raise RuntimeError(f"Query error: {data}")
        else:
            raise RuntimeError(f"Unknown message type: {msg_type}")


class StreamingOceanBaseClient:
    def __init__(
        self,
        db_config: dict,
        max_workers: int = 10,
        chunk_size: int = 1000,
        worker_timeout: float = 1.0
    ):
        """
        :param db_config: {'url': ..., 'user': ..., 'password': ..., 'jar_path': ...}
        :param max_workers: 子进程内线程池大小
        :param chunk_size: 流式查询每批行数
        :param worker_timeout: 内部队列超时（秒）
        """
        self.db_config = db_config
        self.max_workers = max_workers
        self.chunk_size = chunk_size
        self.worker_timeout = worker_timeout

        self._task_queue = Queue()
        self._result_queue = Queue()
        self._lock = threading.Lock()

        # 普通任务：task_id -> Future
        self._pending_futures = {}  # type: dict[str, _FutureResult]

        # 流式任务：task_id -> Queue[(msg_type, data)]
        self._stream_queues = {}    # type: dict[str, queue.Queue]

        self._shutdown = False

        # 启动子进程
        self._worker_proc = Process(
            target=_worker_process,
            args=(self._task_queue, self._result_queue, db_config, max_workers, chunk_size)
        )
        self._worker_proc.start()

        # 启动结果分发线程
        self._dispatcher = threading.Thread(target=self._dispatch_results, daemon=True)
        self._dispatcher.start()

    def submit_query(self, sql: str) -> str:
        """提交普通查询，返回 task_id"""
        if self._shutdown:
            raise RuntimeError("Client is shutting down")
        task_id = str(uuid.uuid4())
        with self._lock:
            self._pending_futures[task_id] = _FutureResult()
        self._task_queue.put({'task_id': task_id, 'sql': sql, 'streaming': False})
        return task_id

    def get_result(self, task_id: str, timeout: Optional[float] = None) -> Tuple[str, Any]:
        """获取普通查询结果"""
        with self._lock:
            future = self._pending_futures.get(task_id)
            if future is None:
                raise ValueError(f"Task {task_id} not found or already retrieved")

        if not future.event.wait(timeout=timeout):
            raise TimeoutError(f"Task {task_id} timed out")

        with self._lock:
            self._pending_futures.pop(task_id, None)

        status, data = future.result
        if status == 'error':
            raise RuntimeError(data)
        return status, data

    def submit_streaming_query(self, sql: str) -> StreamingResult:
        """提交流式查询，返回可迭代对象"""
        if self._shutdown:
            raise RuntimeError("Client is shutting down")
        task_id = str(uuid.uuid4())
        with self._lock:
            self._stream_queues[task_id] = queue.Queue()
        self._task_queue.put({'task_id': task_id, 'sql': sql, 'streaming': True})
        return StreamingResult(self, task_id)

    def _wait_for_stream_message(self, task_id: str, timeout: float = 30) -> Tuple[str, Any]:
        """内部：等待流式任务的下一条消息"""
        start = time.time()
        while True:
            with self._lock:
                q = self._stream_queues.get(task_id)
                if q and not q.empty():
                    return q.get_nowait()

            if timeout and time.time() - start > timeout:
                raise TimeoutError(f"Stream {task_id} timed out")

            time.sleep(0.01)

    def _dispatch_results(self):
        """分发结果到对应 Future 或 Stream Queue"""
        while not self._shutdown:
            try:
                msg = self._result_queue.get(timeout=1)
                if msg is None:
                    break
                task_id, msg_type, data = msg

                with self._lock:
                    # 优先处理流式任务
                    if task_id in self._stream_queues:
                        self._stream_queues[task_id].put((msg_type, data))
                        if msg_type in ('done', 'error'):
                            # 可选：延迟清理，避免竞态
                            pass
                    elif task_id in self._pending_futures:
                        self._pending_futures[task_id].set_result(msg_type, data)
                    # else: 结果已超时丢弃，忽略
            except Exception:
                continue

    def shutdown(self):
        """优雅关闭"""
        if self._shutdown:
            return
        self._shutdown = True
        self._task_queue.put(None)
        self._result_queue.put(None)

        self._worker_proc.join(timeout=10)
        if self._worker_proc.is_alive():
            self._worker_proc.terminate()
            self._worker_proc.join()

        # 清理资源
        with self._lock:
            self._pending_futures.clear()
            self._stream_queues.clear()

    def __del__(self):
        self.shutdown()


# example.py
if __name__ == '__main__':
    db_conf = {
        'url': 'jdbc:oceanbase://127.0.0.1:2883/test',
        'user': 'test_user',
        'password': 'test_pass',
        'jar_path': '/path/to/oceanbase-client-1.1.10.jar'
    }

    client = StreamingOceanBaseClient(db_conf, max_workers=8, chunk_size=500)

    # === 普通查询 ===
    tid1 = client.submit_query("SELECT COUNT(*) FROM huge_table")
    status, result = client.get_result(tid1)
    print("Count:", result)

    # === 流式查询 ===
    try:
        stream = client.submit_streaming_query("SELECT id, name FROM huge_table")
        for i, row in enumerate(stream):
            print(f"Row {i}: {row}")
            if i >= 10:  # 只看前10行
                break
    except Exception as e:
        print("Stream error:", e)

    client.shutdown()
