# 猫团票务 · 活动票务与报名系统

软件工程实验三的桌面实现，依据实验二的设计图编码。

## 环境

- Python 3.11+
- PySide6（界面）、SQLite（标准库）

```bash
python -m pip install -e ".[dev]"
```

## 运行

```bash
python -m ticketing
```

## 测试与检查

```bash
pytest                     # 单元测试
pytest --cov=ticketing     # 覆盖率
pylint ticketing tests     # 代码风格
```

## 构建

```bash
python -m build            # 生成 dist/ 下的 wheel 与 sdist
```

## 目录

```
code/
├── pyproject.toml        构建与依赖配置
├── pylintrc              代码风格规则
├── ticketing/
│   ├── domain/           实体、枚举、状态机、领域异常
│   ├── application/      应用服务（用例编排、事务边界）
│   ├── infrastructure/   SQLite、仓储实现、时钟
│   ├── ui/               PySide6 界面
│   └── main.py           入口
└── tests/                单元测试
```
