# plugin.py
import importlib.util
import importlib, logging, sys
import log, capability, dirs, commands
import system_settings
from typing import Generic, TypeVar, Iterable, cast
from abc import abstractmethod
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

S = TypeVar('S', bound=system_settings.PluginSettings | None)
# 插件主文件必须导出的插件入口类名称
PLUGIN_MAIN = 'PluginMain'

class Plugin(BaseModel, Generic[S]):
    """插件主类基类

    插件元数据以 `pydantic` 字段声明, 子类用带类型注解的类属性给出默认值,
    实例化时由 `pydantic` 统一完成类型校验. 子类还必须实现两个抽象生命周期
    函数, 否则无法实例化.

    插件运行期状态请使用下划线前缀的私有属性(如 `self._client`)
    避免与元数据字段混用, 元数据字段的赋值同样会被校验, 私有属性不会
    """

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        validate_default=True,  # 子类以类属性声明的元数据默认值也要校验
    )

    # 插件必填项
    author: str
    version: str
    description: str
    # 插件可选项
    icon: Path | None = None
    settings: S = cast(S, None)

    # 框架管理或注入的字段, 插件不应修改
    name: str
    storge_path: Path = Field(default_factory=lambda data: dirs.PLUGIN_DATA_PATH / data['name'])
    tmp_path: Path = Field(default_factory=lambda data: dirs.PLUGIN_TMP_PATH / data['name'])
    logger: logging.Logger = Field(default_factory=lambda data: log.new(data['name'], dirs.PLUGIN_LOG_PATH / data['name']))
    capabilities: list[capability.Capability] = Field(default_factory=list)

    @abstractmethod
    def on_load(self) -> None:
        """载入阶段: 由框架调用, 可初始化状态、注册能力、建立外部连接

        抛出的任何异常都会被框架捕获, 并作为插件载入失败的评判标准
        """
        raise NotImplementedError

    @abstractmethod
    def on_unload(self) -> None:
        """卸载阶段: 由框架调用, 插件必须释放自身持有的全部资源"""
        ...

    def regist_capability(self, capability_cls: type[capability.Capability], *args, **kwargs) -> None:
        """注册能力"""
        self.logger.info(f'regist capability {capability_cls.__name__} for {self.name}')

        capability_obj = capability_cls(plugin=self, *args, **kwargs)

        self.capabilities.append(capability_obj)
        capability.regist(self.name, capability_obj)

    def regist_command(self, cmd: str, callback: commands.CMD_CB):
        self.logger.info(f'regist command {cmd} for {self.name}')
        commands.add(cmd, callback)

    @property
    def service_capabilities(self) -> Iterable[capability.ServceCapability]:
        return filter(capability.is_service, self.capabilities)

    @property
    def task_capabilities(self) -> Iterable[capability.TaskCapability]:
        return filter(capability.is_task, self.capabilities)

    async def start_service(self):
        for capability_obj in self.service_capabilities:
            await capability_obj.start()

    async def stop_service(self):
        for capability_obj in self.service_capabilities:
            await capability_obj.stop()


plugin_table: dict[str, Plugin] = {}


def _load(name: str) -> Plugin:
    """载入并校验指定插件, 返回插件主类实例

    :param name: 插件目录名, 同时作为插件唯一标识.
    :raises AttributeError: 插件主文件未导出入口 `PluginMain`
    :raises pydantic.ValidationError: 入口不是 :class:`Plugin` 的派生类, 或插件元数据不合法.
    """
    if name in plugin_table:
        return plugin_table[name]

    log.main.info(f'load plugin {name}')

    plugin_dir = dirs.PLUGIN_PATH / name

    spec = importlib.util.spec_from_file_location(
            name=name,
            submodule_search_locations=[str(plugin_dir.resolve())],
            location=plugin_dir / '__init__.py'
        )

    if spec is None or spec.loader is None:
        raise RuntimeError(f'unable to create plugin {name} spec')

    plugin_module = importlib.util.module_from_spec(spec)

    try:
        sys.modules[name] = plugin_module
        spec.loader.exec_module(plugin_module)
    except:
        sys.modules.pop(name, None)
        raise

    log.main.debug(f'plugin {name} module loaded')
    plugin_main_class = getattr(plugin_module, PLUGIN_MAIN)
    log.main.debug(f'plugin {name} main class loaded')
    # 入口必须是 Plugin 的派生类（排除函数、实例等），由 pydantic 校验。
    plugin_class = TypeAdapter(type[Plugin]).validate_python(plugin_main_class)
    log.main.debug(f'plugin {name} main class validated')

    # 以空数据实例化并校验：必填元数据由子类以带类型注解的类属性默认值
    # 提供，pydantic 在此检查「必填字段是否已填」与字段类型；抽象基类
    # 机制同时检查生命周期函数是否已实现。
    plugin_obj = plugin_class.model_validate({'name': name})
    log.main.debug(f'plugin {name} validated')

    # 将插件的设置项合并到全局设置项中
    if plugin_obj.settings is not None:
        system_settings.plugins[name] = plugin_obj.settings

    plugin_table[name] = plugin_obj

    return plugin_obj

async def unload(name: str) -> None:
    """卸载指定插件, 并调用其卸载生命周期函数"""
    # 调用插件的卸载生命周期函数
    try:
        sys.modules.pop(name, None)
        plugin_obj = plugin_table[name]
        await plugin_obj.stop_service()
        plugin_obj.on_unload()
    except Exception as e:
        log.main.error(f'unload plugin {name} failed: {e}')
    finally:
        # 删除插件的设置项
        system_settings.plugins.pop(name, None)
        # 删除插件注册的能力
        capability.unregist(name)
        # 从插件表移除
        plugin_table.pop(name, None)

def get(name: str) -> Plugin:
    """返回已载入的插件实例"""
    return plugin_table[name]

def all() -> list[str]:
    """返回已载入的插件id列表"""
    return list(plugin_table.keys())

async def loads() -> None:
    """载入插件根目录下的全部插件"""
    # if dirs.PLUGIN_PATH not in sys.path:
    #     sys.path.append(str(dirs.PLUGIN_PATH.resolve()))

    for plugin_path in dirs.PLUGIN_PATH.iterdir():
        if plugin_path.is_dir():
            name = plugin_path.name
            try:
                plugin_obj = _load(name)
                plugin_obj.tmp_path.mkdir(exist_ok=True)
                plugin_obj.storge_path.mkdir(exist_ok=True)
                plugin_obj.on_load()
                await plugin_obj.start_service()
            except Exception as e:
                log.main.error(f'load plugin {name} failed: {e}')
                await unload(name)
