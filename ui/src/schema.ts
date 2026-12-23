// 针对 pydantic 生成的 JSON Schema 的解析与操作工具.

export interface JSONSchema {
    $ref?: string
    title?: string
    description?: string
    type?: string | string[]
    enum?: unknown[]
    default?: unknown
    properties?: Record<string, JSONSchema>
    required?: string[]
    items?: JSONSchema
    prefixItems?: JSONSchema[]
    anyOf?: JSONSchema[]
    oneOf?: JSONSchema[]
    allOf?: JSONSchema[]
    format?: string
    minimum?: number
    maximum?: number
    /** 非标准字段: resolve() 化简 Optional 后打的标记 */
    nullable?: boolean
    [key: string]: unknown
}

export type Kind =
    | 'enum' | 'boolean' | 'integer' | 'number' | 'string'
    | 'array' | 'object'
    | 'json'   // dict / Any / 复杂联合 / 元组等, 退化为 JSON 文本编辑

export const MAX_DEPTH = 12

/** 解 $ref, 并把 Optional[X] (anyOf [X, null]) 化简为 X + nullable 标记 */
export function resolve(schema: JSONSchema, root: JSONSchema): JSONSchema {
    let s = schema
    for (let i = 0; s.$ref && i < 32; i++) s = lookupRef(s.$ref, root) ?? {}

    if (s.allOf?.length === 1) {
        const inner = resolve(s.allOf[0], root)
        return { ...inner, title: s.title ?? inner.title, description: s.description ?? inner.description }
    }
    if (Array.isArray(s.type) && s.type.includes('null')) {
        s = { ...s, type: s.type.filter(t => t !== 'null'), nullable: true }
    }
    const branches = s.anyOf ?? s.oneOf
    if (branches) {
        const nonNull = branches.filter(b => resolve(b, root).type !== 'null')
        if (nonNull.length === 1) {
            const merged: JSONSchema = {
                ...resolve(nonNull[0], root),
                nullable: s.nullable || nonNull.length < branches.length,
                title: s.title ?? resolve(nonNull[0], root).title,
                description: s.description ?? resolve(nonNull[0], root).description,
            }
            if ('default' in s) merged.default = s.default
            return merged
        }
    }
    return s
}

function lookupRef(ref: string, root: JSONSchema): JSONSchema | undefined {
    if (!ref.startsWith('#/')) return undefined
    let cur: unknown = root
    for (const raw of ref.slice(2).split('/')) {
        const part = raw.replace(/~1/g, '/').replace(/~0/g, '~')
        cur = (cur as Record<string, unknown>)?.[part]
    }
    return cur as JSONSchema | undefined
}

export function kindOf(s: JSONSchema): Kind {
    if (s.enum?.length) return 'enum'
    const t = Array.isArray(s.type) ? s.type.find(x => x !== 'null') : s.type
    switch (t) {
        case 'boolean': case 'integer': case 'number': case 'string': return t
        case 'array': return s.prefixItems ? 'json' : 'array'
        case 'object': return s.properties ? 'object' : 'json'
        default: return 'json'
    }
}

export const isScalarKind = (k: Kind) => k !== 'array' && k !== 'object' && k !== 'json'

/** 所有属性都是标量的对象 → 适合行内/网格紧凑布局 (例如 Match) */
export function isCompactObject(s: JSONSchema, root: JSONSchema): boolean {
    const props = Object.values(s.properties ?? {})
    return props.length > 0 && props.every(p => isScalarKind(kindOf(resolve(p, root))))
}

/** 优先用字段自身的 title; $ref 属性没有 title 时由 key 美化得到 */
export function labelFor(key: string, s: JSONSchema): string {
    return s.title ?? key.replace(/[_-]+/g, ' ').replace(/^\w/, c => c.toUpperCase())
}

/** 按 schema 构造新值 (用于"添加表项"), 递归深度封顶防止自引用模型死循环 */
export function defaultValue(schema: JSONSchema, root: JSONSchema, depth = 0): unknown {
    const s = resolve(schema, root)
    if ('default' in s && s.default !== undefined) return clone(s.default)
    if (s.nullable || depth > MAX_DEPTH) return null
    switch (kindOf(s)) {
        case 'enum': return s.enum![0]
        case 'boolean': return false
        case 'integer': case 'number': return 0
        case 'string': return ''
        case 'array': return []
        case 'object': {
            const out: Record<string, unknown> = {}
            for (const [k, sub] of Object.entries(s.properties ?? {}))
                out[k] = defaultValue(sub, root, depth + 1)
            return out
        }
        default: return null
    }
}

/** 用 schema 默认值补齐服务端数据中缺失的字段 (例如插件升级后新增的设置项) */
export function fillDefaults(schema: JSONSchema, root: JSONSchema, value: unknown): unknown {
    const s = resolve(schema, root)
    const kind = kindOf(s)
    if (kind === 'object' && isPlainObject(value)) {
        const out: Record<string, unknown> = { ...value }
        for (const [k, sub] of Object.entries(s.properties ?? {}))
            out[k] = fillDefaults(sub, root, value[k])
        return out
    }
    if (kind === 'array' && Array.isArray(value))
        return value.map(v => fillDefaults(s.items ?? {}, root, v))
    return value === undefined ? defaultValue(schema, root) : value
}

export function clone<T>(v: T): T {
    // 本应用的数据全部来自 JSON API 或 schema 默认值, 是纯 JSON 值,
    // JSON 往返即是完备的深拷贝.
    // 不用 structuredClone: ref() 的深层响应式把对象包成 Proxy,
    // 结构化克隆按内部槽判定类型, Proxy 带 [[ProxyHandler]] 槽, 直接抛 DataCloneError.
    // JSON.stringify 走属性读取取值, 对 Proxy 完全透明.
    // (toRaw 也不够: 只解外层, 展开构造草稿时读到的嵌套对象仍是 Proxy.)
    return v === undefined ? v : JSON.parse(JSON.stringify(v))
}
export function isPlainObject(v: unknown): v is Record<string, unknown> {
    return typeof v === 'object' && v !== null && !Array.isArray(v)
}

export function deepEqual(a: unknown, b: unknown): boolean {
    if (a === b) return true
    if (Array.isArray(a) && Array.isArray(b))
        return a.length === b.length && a.every((x, i) => deepEqual(x, b[i]))
    if (!isPlainObject(a) || !isPlainObject(b)) return false
    const ka = Object.keys(a), kb = Object.keys(b)
    return ka.length === kb.length && ka.every(k => k in b && deepEqual(a[k], b[k]))
}

export interface Patch {
    path: string[]
    op: 'set'
    value: unknown
}

/**
 * 对比编辑前后的值, 生成最小 PATCH 集合:
 * - 对象: 递归到每个属性, 得到细粒度路径 (如 network/port)
 * - 数组/标量: 整体比较, 有变化则 set 整体替换.
 *   数组只用整表 set, 不用 add/del, 避免多处编辑时的下标漂移.
 */
export function collectPatches(
    schema: JSONSchema | undefined, root: JSONSchema,
    before: unknown, after: unknown,
    path: string[], out: Patch[],
): void {
    const s = schema ? resolve(schema, root) : undefined
    if (s && kindOf(s) === 'object' && isPlainObject(before) && isPlainObject(after)) {
        for (const k of new Set([...Object.keys(before), ...Object.keys(after)]))
            collectPatches(s.properties?.[k], root, before[k], after[k], [...path, k], out)
        return
    }
    if (!deepEqual(before, after)) out.push({ path, op: 'set', value: after })
}
