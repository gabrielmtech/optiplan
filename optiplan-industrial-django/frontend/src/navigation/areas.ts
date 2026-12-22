import {
  Activity, BarChart3, Boxes, ClipboardCheck, Cpu, Database, Factory, Gauge, GitCompareArrows, Settings,
  ShoppingCart, Wrench, type LucideIcon,
} from "lucide-react";

/**
 * Estado real de cada área:
 *  - "partial": possui telas funcionais baseadas na API existente (somente leitura nesta versão);
 *  - "planned": ainda sem funcionalidade; a tela apenas explica o que está previsto.
 */
export type AreaStatus = "partial" | "planned";

export interface AreaDefinition {
  key: string;
  label: string;
  path: string;
  icon: LucideIcon;
  status: AreaStatus;
  summary: string;
  /** Itens previstos (plano), nunca apresentados como funcionalidade existente. */
  planned: string[];
  /** Pré-requisito técnico conhecido. */
  dependsOn?: string;
  /** Observação honesta sobre o que a API já oferece, quando houver. */
  apiNote?: string;
}

export const AREAS: AreaDefinition[] = [
  {
    key: "overview", label: "Visão geral", path: "/visao-geral", icon: Gauge, status: "partial",
    summary: "Indicadores calculados a partir dos dados cadastrados.",
    planned: ["Meta × programado × realizado", "Estoque disponível e materiais em risco", "Gargalos e alertas operacionais"],
    dependsOn: "Depende de metas, estoque com status e snapshot do motor (Etapas 2B a 4).",
  },
  {
    key: "master-data", label: "Cadastros", path: "/cadastros", icon: Database, status: "partial",
    summary: "Consulta de produtos e equipamentos cadastrados.",
    planned: ["Edição de produtos, equipamentos, rotas e linhas", "Famílias e plantas como cadastros próprios", "Turnos e calendários"],
    dependsOn: "Famílias, plantas e parâmetros novos exigem alteração de schema (Etapa 2B).",
  },
  {
    key: "importacao", label: "Importação V10", path: "/importacao", icon: Boxes, status: "partial",
    summary: "Upload, pré-análise (dry-run), conciliação de ocorrências e carga V10.",
    planned: ["Reprocessamento automático de lotes após resolução de alias"],
  },
  {
    key: "rotas", label: "Rotas", path: "/rotas", icon: GitCompareArrows, status: "partial",
    summary: "Consulta de rotas mestre (Tabela5), variantes (Rotas_Abertas) e equipamentos alternativos.",
    planned: ["Edição interativa de rotas"],
  },
  {
    key: "oee", label: "OEE", path: "/oee", icon: Activity, status: "partial",
    summary: "OEE importado vs manual vigente com histórico imutável.",
    planned: ["Integração online COGTIVE"],
  },
  {
    key: "demand", label: "Demanda e metas", path: "/demanda-metas", icon: BarChart3, status: "planned",
    summary: "Metas por família, demanda por produto e comparação com a programação.",
    planned: ["Cadastro de metas por família", "Demanda pendente por período e prioridade", "Meta × programado × realizado"],
    dependsOn: "Metas por família exigem novas tabelas (Etapa 2B).",
    apiNote: "A API já expõe /api/demand/ (demanda por produto), mas esta tela ainda não existe.",
  },
  {
    key: "inventory", label: "Estoque", path: "/estoque", icon: Boxes, status: "planned",
    summary: "Disponibilidade de materiais e produtos.",
    planned: ["Estoque disponível, reservado, bloqueado e em inspeção", "Lote e validade", "Estrutura de materiais (BOM) simples"],
    dependsOn: "Status, lote, validade e BOM exigem alteração de schema (Etapa 2B).",
    apiNote: "A API já expõe /api/inventory/, sem os status de qualidade previstos.",
  },
  {
    key: "procurement", label: "Compras", path: "/compras", icon: ShoppingCart, status: "planned",
    summary: "Fornecedores, pedidos e previsão de recebimento.",
    planned: ["Fornecedores", "Pedidos de compra e previsão de recebimento", "Materiais em trânsito"],
    dependsOn: "Fornecedores e recebimentos exigem novas tabelas (Etapa 2B).",
    apiNote: "A API já expõe /api/purchases/ (pedidos), mas esta tela ainda não existe.",
  },
  {
    key: "production", label: "Produção", path: "/producao", icon: Factory, status: "planned",
    summary: "Programação e acompanhamento da produção.",
    planned: ["Programação por linha e equipamento", "Produzido × programado", "Paradas e ocorrências"],
    dependsOn: "Exige registro de produção realizado, ainda inexistente.",
  },
  {
    key: "monitoring", label: "Monitoramento", path: "/monitoramento", icon: Activity, status: "planned",
    summary: "OEE e acompanhamento industrial.",
    planned: ["OEE manual com disponibilidade, performance e qualidade", "Histórico por equipamento e produto", "Integrações COGTIVE e Traksys (somente estrutura, sem acesso presumido)"],
    dependsOn: "Componentes do OEE e janelas históricas exigem alteração de schema (Etapa 2B).",
    apiNote: "A API já expõe /api/oee/, sem os componentes disponibilidade, performance e qualidade.",
  },
  {
    key: "maintenance", label: "Manutenção", path: "/manutencao", icon: Wrench, status: "planned",
    summary: "Indisponibilidade planejada de equipamentos.",
    planned: ["Janelas de manutenção e paradas programadas", "Impacto na capacidade"],
    apiNote: "A API já expõe /api/downtimes/ (paradas programadas), mas esta tela ainda não existe.",
  },
  {
    key: "quality", label: "Qualidade", path: "/qualidade", icon: ClipboardCheck, status: "planned",
    summary: "Liberação e bloqueio de materiais e lotes.",
    planned: ["Status de liberação de materiais", "Bloqueios e inspeção"],
    dependsOn: "Exige status de qualidade em estoque (Etapa 2B).",
  },
  {
    key: "optimization", label: "Otimização", path: "/otimizacao", icon: Cpu, status: "partial",
    summary: "Consulta das execuções do motor já registradas.",
    planned: ["Criação e comparação de cenários", "Execução com snapshot imutável e versão do motor", "Demanda não atendida com causa e restrições"],
    dependsOn: "Execução pela interface fica para depois das correções do motor (Etapa 3).",
  },
  {
    key: "decision-center", label: "Centro de decisão", path: "/centro-de-decisao", icon: GitCompareArrows, status: "planned",
    summary: "Alertas, recomendações, riscos e aprovações.",
    planned: ["Recomendações com evidências", "Aprovação, rejeição ou revisão com autor e justificativa", "Histórico de decisões"],
    dependsOn: "Aprovações e auditoria exigem novas tabelas (Etapas 2B e 4).",
  },
  {
    key: "admin", label: "Administração", path: "/administracao", icon: Settings, status: "partial",
    summary: "Acesso ao Django Admin e à documentação da API.",
    planned: ["Perfis e permissões por função", "Trilha de auditoria", "Gestão de usuários pela interface"],
    dependsOn: "Perfis e auditoria exigem alteração de schema (Etapa 2B).",
  },
];

export const AREA_BY_PATH = new Map(AREAS.map((area) => [area.path, area]));
