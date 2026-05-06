# shujuku3_refactor

这是 `shujuku3` 的重构版，针对以下六项改进进行了落地实现：

1. 可维护性：拆分主窗口巨石类为 `controllers / services / repositories / core / threads`。
2. 查询与过滤可靠性：过滤逻辑移至 `RecordService.apply_filter`，不再拼接 SQL 字符串。
3. 文件处理鲁棒性：导入使用校验 + 回滚；批量复制使用线程并回传错误。
4. 分析性能优化：`AnalysisService` 增加音频与频谱 LRU 缓存。
5. 跨平台与路径安全：统一 `pathlib`，`safe_child` 防越权路径拼接。
6. 数据完整性治理：`migration.py` 自动迁移、补齐列并创建唯一索引/查询索引。

## 启动

```bash
cd Resume_Projects/shujuku3_refactor
pip install -r requirements.txt
python app.py
```

## 目录结构

- `controllers/`：窗口控制器与事件编排。
- `services/`：业务逻辑（过滤、导入导出、分析缓存）。
- `repositories/`：SQLite 数据读写与事务封装。
- `core/`：模型、迁移、路径安全工具。
- `threads/`：异步文件任务。
- `ui/`：复用原 Qt Designer 生成 UI 文件。
