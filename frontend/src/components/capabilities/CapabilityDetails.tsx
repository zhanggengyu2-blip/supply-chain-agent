import type { ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { CatalogSkill, CatalogSubagent, CatalogTool } from "@/lib/types";
import { capabilityLabel } from "./labels";

interface ToolReferences {
  availableTools: ReadonlySet<string>;
  onOpenTool: (name: string) => void;
}

function DetailHeading({ title, name, description, badge, write = false }: {
  title: string;
  name: string;
  description: string;
  badge: string;
  write?: boolean;
}) {
  return (
    <header>
      <div className="flex flex-wrap items-center gap-2.5">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900 [overflow-wrap:anywhere] md:text-[28px]">{title}</h1>
        <span className={`rounded-md px-2 py-1 text-xs font-medium ${write ? "bg-amber-50 text-amber-800" : "bg-blue-50 text-blue-700"}`}>
          {badge}
        </span>
      </div>
      {title !== name && <code className="mt-1.5 block text-sm text-gray-500 [overflow-wrap:anywhere]">{name}</code>}
      {description && <p className="mt-4 text-sm leading-6 text-gray-700">{description}</p>}
    </header>
  );
}

function DetailSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-6 border-t border-gray-200 pt-4">
      <h2 className="mb-3 text-sm font-semibold text-gray-900">{title}</h2>
      {children}
    </section>
  );
}

function RelatedTools({ names, label = "相关 MCP 工具", availableTools, onOpenTool }: ToolReferences & { names: string[]; label?: string }) {
  return (
    <DetailSection title={label}>
      {names.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {names.map((name) => (
            <li key={name}>
              <button
                type="button"
                disabled={!availableTools.has(name)}
                onClick={() => onOpenTool(name)}
                className="min-h-9 rounded-lg border border-gray-200 px-2.5 py-1.5 text-left text-xs text-blue-700 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:bg-gray-50 disabled:text-gray-500"
              >
                {capabilityLabel("tools", name)}
              </button>
            </li>
          ))}
        </ul>
      ) : <p className="text-sm text-gray-500">暂无关联工具</p>}
      {names.some((name) => !availableTools.has(name)) && (
        <p className="mt-2 text-xs text-gray-500">灰色工具当前不可用</p>
      )}
    </DetailSection>
  );
}

export function SkillDetails({ skill, ...links }: ToolReferences & { skill: CatalogSkill }) {
  const instructions = skill.content.replace(/^#[ \t]+[^\r\n]+(?:\r?\n|$)/, "").trim();
  return (
    <>
      <DetailHeading title={capabilityLabel("skills", skill.name)} name={skill.name} description={skill.description} badge="内置技能" />
      <RelatedTools names={skill.tool_names} {...links} />
      <DetailSection title="技能内容">
        {instructions ? (
          <div className="markdown-body overflow-x-auto text-sm text-gray-800 [overflow-wrap:anywhere]">
            <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml>{instructions}</ReactMarkdown>
          </div>
        ) : <p className="text-sm text-gray-500">暂无技能内容</p>}
      </DetailSection>
    </>
  );
}

export function SubagentDetails({ subagent, ...links }: ToolReferences & { subagent: CatalogSubagent }) {
  return (
    <>
      <DetailHeading title={capabilityLabel("subagents", subagent.name)} name={subagent.name} description={subagent.description} badge={subagent.source === "config" ? "项目配置" : "通用角色"} />
      <RelatedTools names={subagent.tool_names} label="已分配的 MCP 工具" {...links} />
    </>
  );
}

function asSchema(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

function schemaType(schema: Record<string, unknown>): string {
  const alternatives = schema.anyOf ?? schema.oneOf;
  if (Array.isArray(alternatives)) {
    return alternatives.map((option) => schemaType(asSchema(option))).join(" / ");
  }
  return typeof schema.type === "string" ? schema.type : "—";
}

export function ToolDetails({ tool }: { tool: CatalogTool }) {
  const write = tool.access === "mock_write";
  const [summary, documentation] = tool.description.split(/\n\s*\n/, 2);
  const parameters = Object.entries(asSchema(tool.input_schema.properties));
  const required = Array.isArray(tool.input_schema.required) ? tool.input_schema.required : [];
  const argumentDocs = tool.description.split(/\n\s*返回值\s*[:：]/, 1)[0];
  const returnDocs = tool.description.match(/(?:^|\n)\s*返回值\s*[:：]\s*([\s\S]+)$/)?.[1].trim();

  return (
    <>
      <DetailHeading title={capabilityLabel("tools", tool.name)} name={tool.name} description={summary} badge={write ? "模拟写入 · 需审批" : "查询"} write={write} />
      <DetailSection title="输入参数">
        {parameters.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[460px] text-left text-sm">
              <thead className="text-xs text-gray-500">
                <tr>
                  <th scope="col" className="pb-2.5 pr-3 font-medium">参数</th>
                  <th scope="col" className="pb-2.5 pr-3 font-medium">类型</th>
                  <th scope="col" className="pb-2.5 pr-3 font-medium">必填</th>
                  <th scope="col" className="pb-2.5 pr-3 font-medium">默认值</th>
                  <th scope="col" className="pb-2.5 font-medium">说明</th>
                </tr>
              </thead>
              <tbody className="text-gray-700">
                {parameters.map(([name, value]) => {
                  const schema = asSchema(value);
                  const description = typeof schema.description === "string" ? schema.description
                    : argumentDocs.split("\n").map((line) => line.trim()).find((line) => line.startsWith(`${name}:`) || line.startsWith(`${name}：`))?.slice(name.length + 1).trim();
                  return (
                    <tr key={name} className="border-t border-gray-100 align-top">
                      <th scope="row" className="py-2.5 pr-3 font-normal"><code>{name}</code></th>
                      <td className="py-2.5 pr-3"><code>{schemaType(schema)}</code></td>
                      <td className="py-2.5 pr-3">{required.includes(name) ? "是" : "否"}</td>
                      <td className="py-2.5 pr-3"><code>{"default" in schema ? JSON.stringify(schema.default) : "—"}</code></td>
                      <td className="py-2.5">{description || "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : <p className="text-sm text-gray-500">此工具无需传参</p>}
      </DetailSection>
      {returnDocs && <DetailSection title="返回内容"><p className="whitespace-pre-line text-sm leading-6 text-gray-700">{returnDocs}</p></DetailSection>}
      {(documentation || Object.keys(tool.input_schema).length > 0) && (
        <details className="mt-6 border-t border-gray-200 pt-4 text-sm text-gray-700">
          <summary className="cursor-pointer font-medium text-gray-900">查看完整工具定义</summary>
          {documentation && <p className="mt-3 whitespace-pre-line leading-6">{tool.description}</p>}
          <pre className="mt-3 overflow-x-auto rounded-lg bg-gray-50 p-3 text-xs leading-relaxed">
            {JSON.stringify(tool.input_schema, null, 2)}
          </pre>
        </details>
      )}
    </>
  );
}
