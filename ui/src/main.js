import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import 'element-plus/dist/index.css'
import JsonEditor from 'vue-json-ui-editor'
import App from './App.vue'
import router from './router'
import ScalarArrayEditor from './components/ScalarArrayEditor.vue'
import './style.css'

const app = createApp(App)

// 将 json-editor 的控件映射到 element-plus 组件
JsonEditor.setComponent('form', 'el-form', ({ vm }) => ({
  model: vm.model,
  'label-width': '160px',
}))
JsonEditor.setComponent('label', 'el-form-item', ({ field }) => ({
  label: field.label,
  prop: field.name,
}))
JsonEditor.setComponent('text', 'el-input')
JsonEditor.setComponent('email', 'el-input')
JsonEditor.setComponent('url', 'el-input')
JsonEditor.setComponent('password', 'el-input')
JsonEditor.setComponent('number', 'el-input-number')
JsonEditor.setComponent('integer', 'el-input-number')
JsonEditor.setComponent('boolean', 'el-switch')
JsonEditor.setComponent('select', 'el-select')
JsonEditor.setComponent('option', 'el-option')
JsonEditor.setComponent('textarea', 'el-input', { type: 'textarea' })
JsonEditor.setComponent('error', 'el-alert', ({ vm }) => ({
  type: 'error',
  title: vm.error,
  showIcon: true,
}))
JsonEditor.setComponent('arrayadd', 'el-button', () => ({
  type: 'primary',
  plain: true,
  icon: 'Plus',
  label: '添加',
}))
JsonEditor.setComponent('arrayremove', 'el-button', () => ({
  type: 'danger',
  plain: true,
  icon: 'Delete',
  label: '删除',
}))
// 标量数组(如 list[str])的行式编辑器
JsonEditor.setComponent('arraygroup', ScalarArrayEditor, ({ field }) => ({
  disabled: field.disabled || field.readOnly,
}))
// 隐藏编辑器自带的 Submit 按钮(页面有自己的保存/重置按钮)
JsonEditor.setComponent('button', 'el-button', () => ({
  style: { display: 'none' },
}))

app.use(ElementPlus)
// 全局注册图标组件, 使 el-button 的 icon="Plus" 等字符串写法可用
for (const [name, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(name, component)
}
app.use(router)
app.component('JsonEditor', JsonEditor)
app.mount('#app')
