/**
 * JSON Schema $ref/$defs 解引用工具。
 * vue-json-ui-editor 不支持 $ref/$defs, 渲染时会直接把对象显示成 [object Object],
 * 这里在把 schema 交给编辑器之前把所有 $ref 展开为内联定义。
 */

const MAX_DEPTH = 32

function resolvePointer(rootDefs, ref) {
  if (typeof ref !== 'string' || !ref.startsWith('#/')) return null
  const parts = ref
    .slice(2)
    .split('/')
    .map((p) => p.replace(/~1/g, '/').replace(/~0/g, '~'))
  let node = rootDefs
  for (const part of parts) {
    if (node === null || typeof node !== 'object') return null
    node = node[part]
  }
  return node ?? null
}

/**
 * 展开 schema 中的 $ref。返回新对象, 不修改入参。
 * - 循环引用: 保留 $ref 节点原样(编辑器会按 JSON 展示, 不会崩溃)
 * - $ref 的兄弟键优先于被引用定义中的同名键
 */
export function dereferenceSchema(schema) {
  if (schema === null || typeof schema !== 'object') return schema

  // 指针形如 #/$defs/Name 或 #/definitions/Name,
  // 因此根容器需要保留 $defs / definitions 这一层键
  const rootDefs = {}
  if (schema.definitions) rootDefs.definitions = schema.definitions
  if (schema.$defs) rootDefs.$defs = schema.$defs

  const seen = new Set()

  function walk(node, depth) {
    if (node === null || typeof node !== 'object') return node
    if (Array.isArray(node)) return node.map((item) => walk(item, depth))
    if (depth > MAX_DEPTH) return node

    if (typeof node.$ref === 'string') {
      const key = node.$ref
      if (seen.has(key)) return { ...node } // 循环引用, 保留原样
      const target = resolvePointer(rootDefs, node.$ref)
      if (target === null) return { ...node }
      seen.add(key)
      const resolved = walk(structuredClone(target), depth + 1)
      seen.delete(key)
      // 兄弟键(title/description/default 等)覆盖被引用定义
      const { $ref, ...siblings } = node
      return { ...resolved, ...siblings }
    }

    const out = {}
    for (const [key, value] of Object.entries(node)) {
      out[key] = walk(value, depth + 1)
    }
    return out
  }

  const result = walk(schema, 0)
  delete result.$defs
  delete result.definitions
  return result
}
