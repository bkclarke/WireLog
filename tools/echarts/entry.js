// WireLog's ECharts build: only what the plots, calibration and dashboard pages use.
import * as echarts from 'echarts/core';
import { LineChart, ScatterChart, GaugeChart } from 'echarts/charts';
import {
  GridComponent, TooltipComponent, LegendComponent, BrushComponent, ToolboxComponent,
  MarkLineComponent, MarkAreaComponent, MarkPointComponent, GraphicComponent, TitleComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([
  LineChart, ScatterChart, GaugeChart,
  GridComponent, TooltipComponent, LegendComponent, BrushComponent, ToolboxComponent,
  MarkLineComponent, MarkAreaComponent, MarkPointComponent, GraphicComponent, TitleComponent,
  CanvasRenderer,
]);
window.echarts = echarts;
