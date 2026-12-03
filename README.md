# 海洋环境监测数据分析系统

海洋学家、监测工程师和数据分析师共同管理海洋监测站点，记录水质与生物多样性数据，分析生态环境变化趋势后按监测周期编制评估报告。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 站点登记 | `station_register` | 监测站点 | 站点编号、站点名称、所属海域 |
| 水质监测 | `water_quality` | 水质数据 | 监测站点、水温读数、盐度读数 |
| 浮游生物调查 | `plankton_survey` | 浮游生物记录 | 调查站点、网具型号、采样深度 |
| 底栖生物调查 | `benthos_survey` | 底栖生物记录 | 调查站点、底质类型、采样工具 |
| 沉积物分析 | `sediment_analysis` | 沉积物样品 | 采样站点、采样深度、粒度组成 |
| 营养盐监测 | `nutrient_monitor` | 营养盐数据 | 监测站点、硝酸盐浓度、磷酸盐浓度 |
| 赤潮预警 | `red_tide_alert` | 赤潮记录 | 发生海域、优势藻种、藻密度 |
| 海气观测 | `meteorological_obs` | 气象数据 | 观测站点、风速读数、风向数据 |
| 海流测量 | `current_measure` | 海流数据 | 测量站点、流速数据、流向数据 |
| 生物多样性评估 | `biodiversity_index` | 评估记录 | 评估区域、Shannon指数、Simpson指数 |
| 污染源排查 | `pollution_source` | 排查记录 | 排查区域、污染类型、疑似来源 |
| 栖息地制图 | `habitat_map` | 栖息地图层 | 图层名称、覆盖海域、底质类型 |
| 设备部署 | `equipment_deploy` | 设备记录 | 设备编号、设备类型、部署站点 |
| 数据校准 | `data_calibration` | 校准记录 | 仪器编号、校准项目、标准值 |
| 调查航次 | `research_voyage` | 航次档案 | 航次编号、调查海域、起止日期 |
| 模型模拟 | `model_simulation` | 模拟记录 | 模拟主题、模型类型、输入参数 |
| 评价报告 | `assessment_report` | 报告档案 | 报告标题、监测周期、评价海域 |
| 协作单位 | `cooperation_unit` | 协作档案 | 单位名称、协作内容、协作周期 |

### 污染复采调度（污染源排查页内）

排查员在污染源排查页通过「污染复采调度」面板，从剩余线索中定位下个复采点：

- `GET /api/resampling/claimable?sea_area=` 只返回所选海域**仍未经复核**的来源；
  已排除的邻段油迹（污染程度=已排除）和已复核来源不能领取、不占用复采点。
- `POST /api/resampling/slips/claim` 领取污染复采签条；同一复采点同一时段只允许
  一张有效签条，冲突直接拒绝（不同时段可正常领取）。
- `POST /api/resampling/slips/{id}/confirm-field` 原班发出出现场确认；若同点同窗的
  改派申请未定稿，签条进入「调度冻结」，两个派遣请求并存待裁决。
- `POST /api/resampling/requests` 另一班按调度流程提交同点同窗改派（须写明交汇关系
  原因），`/requests/{id}/dispatch` 记录另一班出动确认，`/requests/{id}/decision`
  由调度接纳或驳回：
  - 出现场前接纳：原签条置「已撤回」并保留撤回记录与接手人，新签条落到接手来源，
    同点同窗始终只有一张有效签条；
  - 驳回：原签条解除冻结，继续按原来源复查，驳回后允许再次申请改派；
  - 已出现场并回报样品的签条不再接纳改派，样品留在实际执行来源下。
- `POST /api/resampling/slips/{id}/materials` 回报现场采样材料，材料归到签条的
  实际执行来源，评价证据写明本次实际按哪个来源复查（含改派撤回轨迹）。
- `GET /api/resampling/report-materials?sea_area=` 评价报告按污染复采签条取实际回报
  的现场材料；评价报告页内置「污染复采现场材料」面板直接取证。

签条与改派申请分别落在 `resampling_slip`、`reassign_request` 两个数据表，
领域规则集中在 `backend/app/services/resampling.py`，路由在
`backend/app/routers/resampling.py`。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
