import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import JsonEditor from 'vue-json-ui-editor'
import App from './App.vue'
import router from './router'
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
JsonEditor.setComponent('arrayadd', 'el-button')
JsonEditor.setComponent('arrayremove', 'el-button')

app.use(ElementPlus)
app.use(router)
app.component('JsonEditor', JsonEditor)
app.mount('#app')
