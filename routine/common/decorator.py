"""装饰器
"""
import builtins as exceptions
import sys
import socket
import threading
from typing import Any

from routine.lib import socks
from routine.conf.settings import PROXY_IP, PROXY_PORT


# 单例全局锁
single_lock = threading.Lock()

def singleton(cls):
    """单例类装饰器"""
    # 创建一个字典用来保存类的实例对象
    _instance = {}
 
    def _singleton(*args, **kwargs):
        global single_lock
        # 先判断这个类是否实例化单例对象，避免每次进来都是获取线程锁造成资源浪费
        if cls not in _instance.keys():
            # 避免多线程问题
            with single_lock:
                if cls not in _instance.keys():
                    _instance[cls] = cls(*args, **kwargs)  # 创建一个对象,并保存到字典当中
        # 将实例对象返回
        return _instance[cls]
 
    return _singleton

# 代理全局锁
socket_lock = threading.Lock()

def proxy_lock(open_proxy: bool=False):
    """多线程代理锁装饰器
    """
    def lock_decorator(func):
        def wrapper(*args, **kwargs):
            global socket_lock
            with socket_lock:
                socket.socket = socks.socksocket
                if open_proxy:
                    socks.setdefaultproxy(socks.PROXY_TYPE_HTTP, PROXY_IP, PROXY_PORT)
                else:
                    socks.setdefaultproxy()
                result = func(*args, **kwargs)
            
            return result
        return wrapper
    return lock_decorator


class KThread(threading.Thread):
    """供timeout装饰器使用
    A subclass of threading.Thread, with a kill()
    method.
    Come from:
    Kill a thread in Python:
    http://mail.python.org/pipermail/python-list/2004-May/260937.html
    """

    def __init__(self, *args, **kwargs):
        threading.Thread.__init__(self, *args, **kwargs)
        self.killed = False

    def start(self):
        """Start the thread."""
        self.__run_backup = self.run
        self.run = self.__run  # Force the Thread to install our trace.
        threading.Thread.start(self)

    def __run(self):
        """Hacked run function, which installs the
        trace."""
        sys.settrace(self.globaltrace)
        self.__run_backup()
        self.run = self.__run_backup

    def globaltrace(self, frame, why, arg):
        if why == 'call':
            return self.localtrace
        else:
            return None

    def localtrace(self, frame, why, arg):
        if self.killed:
            if why == 'line':
                raise SystemExit()
        return self.localtrace

    def kill(self):
        self.killed = True


def timeout(seconds):
    """超时装饰器，指定超时时间
    若被装饰的方法在指定的时间内未返回，则抛出Timeout异常"""
    def timeout_decorator(func):
        """真正的装饰器"""
        def _new_func(oldfunc, result, oldfunc_args, oldfunc_kwargs):
            try:
                result.append(oldfunc(*oldfunc_args, **oldfunc_kwargs))
            except Exception as e:
                result.append(e)

        def _(*args, **kwargs):
            result = []
            new_kwargs = {  # create new args for _new_func, because we want to get the func return val to result list
                'oldfunc': func,
                'result': result,
                'oldfunc_args': args,
                'oldfunc_kwargs': kwargs
            }

            thd = KThread(target=_new_func, args=(), kwargs=new_kwargs)
            thd.start()
            thd.join(seconds)
            alive = thd.isAlive()
            thd.kill()  # kill the child thread

            if alive:
                # raise Timeout(u'function run too long, timeout %d seconds.' % seconds)
                # try:
                #     raise Timeout(u'function run too long, timeout %d seconds.' % seconds)
                raise RuntimeError(func.__name__ + '执行超时！')
                # finally:
                #   return u'function run too long, timeout %d seconds.' % seconds
            else:
                if isinstance(result[0], exceptions.Exception):
                    raise Exception(result[0])
                else:
                    return result[0]

        _.__name__ = func.__name__
        _.__doc__ = func.__doc__
        return _

    return timeout_decorator


# 组件服务全局容器
components: dict = {}
services = components


class Component:
    """组件服务注册类
    """
    def __init__(self, key: str=None) -> None:
        self.key = key
    
    def __call__(self, cls) -> Any:
        if not self.key:
            self.key = cls

        if self.key in components.keys():
            # 重复导入模块的时候可能会报错，判断已注册的类与cls是否相同，相同则不再报错
            if components[self.key].__name__ == cls.__name__:
                return cls
            raise Exception(f'组件服务{self.key}已注册，请勿重复注册！')
        
        components[self.key] = cls

        return cls


# 组件别名
Service = Component


class Inject:
    """组件服务注入类，类实例名称使用cls_开头，类参数名称使用param_开头。
    USAGE:@Inject(cls_p=Person, param_age=18, param_name='帮主')
    """
    def __init__(self, **kwargs) -> None:
        # 提取注册类及类实例化所需的参数
        self.inject_cls = dict()
        self.inject_cls_params = dict()
        for key, value in kwargs.items():
            if key.startswith('cls_'):
                if self.inject_cls:
                    raise Exception('每次只能注入一个实例对象！')
                self.inject_cls[key.replace('cls_','')] = value
            elif key.startswith('param_'):
                self.inject_cls_params[key.replace('param_','')] = value
    
    def __call__(self, cls) -> Any:
        cls_init = cls.__init__

        # 将注册的组件服务类实例注入到被装饰的类中
        def _inject_members(obj):
            for attr_name, class_name in self.inject_cls.items():
                class_ = components.get(class_name)
                if class_:
                    setattr(obj, attr_name, class_(**self.inject_cls_params))
                else:
                    raise Exception(f'未查询到要注入的组件或服务：{class_name}，请先进行注册！')

        def __init__(_self, *args: Any, **kwargs: Any) -> None:
            cls_init(_self, *args, **kwargs)
            _inject_members(_self)

        cls.__init__ = __init__

        return cls
    

# class Inject:
#     """组件服务注入类，不能注入有参数的类
#     """
#     def __init__(self, **kwargs) -> None:
#         self.kwargs = kwargs
    
#     def __call__(self, cls) -> Any:
#         cls_init = cls.__init__

#         # 将注册的组件服务类实例注入到装饰的类中，目前组件或服务没有参数
#         def _inject_members(obj):
#             for attr_name, class_name in self.kwargs:
#                 class_ = components.get(class_name)
#                 if class_:
#                     setattr(obj, attr_name, class_())

#         def __init__(_self, *args: Any, **kwargs: Any) -> None:
#             cls_init(_self, *args, **kwargs)
#             _inject_members(_self)

#         cls.__init__ = __init__

#         return cls

