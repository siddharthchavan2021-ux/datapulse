import type { LineageEdgeData, LineageNodeData } from '../types/lineage'

export const LINEAGE_NODE_WIDTH = 252
export const LINEAGE_NODE_HEIGHT = 126
const COLUMN_GAP = 168
const ROW_GAP = 44

export interface PositionedLineageLayout {
  positions: Map<string, { x: number; y: number }>
  columnBySlug: Map<string, number>
  maxBottomY: number
}

/**
 * Deterministic left-to-right layered layout computed dynamically from API edges.
 * - Uses longest-path topological depth so upstream sources align left and consumers right.
 * - Places nodes with skip-column edges toward the bottom of their column so bypass
 *   edges can route cleanly underneath intermediate columns with zero node overlaps.
 */
export function computeLineageLayout(
  nodes: LineageNodeData[],
  edges: LineageEdgeData[],
): PositionedLineageLayout {
  const columnBySlug = new Map<string, number>()
  const nodeSlugs = new Set(nodes.map((node) => node.slug))

  const inDegree = new Map<string, number>()
  const outgoing = new Map<string, string[]>()
  for (const node of nodes) {
    inDegree.set(node.slug, 0)
    outgoing.set(node.slug, [])
    columnBySlug.set(node.slug, 0)
  }

  for (const edge of edges) {
    if (!nodeSlugs.has(edge.source_slug) || !nodeSlugs.has(edge.target_slug)) {
      continue
    }
    outgoing.get(edge.source_slug)!.push(edge.target_slug)
    inDegree.set(edge.target_slug, (inDegree.get(edge.target_slug) ?? 0) + 1)
  }

  const queue: string[] = []
  for (const node of nodes) {
    if ((inDegree.get(node.slug) ?? 0) === 0) {
      queue.push(node.slug)
    }
  }

  const visitedCount = new Map<string, number>()
  while (queue.length > 0) {
    const current = queue.shift()!
    const currentCol = columnBySlug.get(current) ?? 0
    for (const next of outgoing.get(current) ?? []) {
      const candidateCol = currentCol + 1
      if (candidateCol > (columnBySlug.get(next) ?? 0)) {
        columnBySlug.set(next, candidateCol)
      }
      const nextRemaining = (inDegree.get(next) ?? 1) - 1
      inDegree.set(next, nextRemaining)
      visitedCount.set(next, (visitedCount.get(next) ?? 0) + 1)
      if (nextRemaining === 0) {
        queue.push(next)
      }
    }
  }

  // Track maximum skip span per node so skip-edge nodes sit on the lower edge of their column
  const maxSpanBySlug = new Map<string, number>()
  for (const node of nodes) {
    maxSpanBySlug.set(node.slug, 1)
  }
  for (const edge of edges) {
    const srcCol = columnBySlug.get(edge.source_slug)
    const tgtCol = columnBySlug.get(edge.target_slug)
    if (srcCol === undefined || tgtCol === undefined) continue
    const span = tgtCol - srcCol
    if (span > (maxSpanBySlug.get(edge.source_slug) ?? 1)) {
      maxSpanBySlug.set(edge.source_slug, span)
    }
  }

  const columns = new Map<number, LineageNodeData[]>()
  for (const node of nodes) {
    const col = columnBySlug.get(node.slug) ?? 0
    if (!columns.has(col)) columns.set(col, [])
    columns.get(col)!.push(node)
  }

  let maxColumnHeight = 0
  for (const colNodes of columns.values()) {
    colNodes.sort((a, b) => {
      const spanA = maxSpanBySlug.get(a.slug) ?? 1
      const spanB = maxSpanBySlug.get(b.slug) ?? 1
      if (spanA !== spanB) return spanA - spanB
      return a.name.localeCompare(b.name)
    })
    const height =
      colNodes.length * LINEAGE_NODE_HEIGHT + Math.max(0, colNodes.length - 1) * ROW_GAP
    if (height > maxColumnHeight) maxColumnHeight = height
  }

  const positions = new Map<string, { x: number; y: number }>()
  let maxBottomY = 0
  const sortedColIndices = [...columns.keys()].sort((a, b) => a - b)

  for (const colIndex of sortedColIndices) {
    const colNodes = columns.get(colIndex)!
    const colHeight =
      colNodes.length * LINEAGE_NODE_HEIGHT + Math.max(0, colNodes.length - 1) * ROW_GAP
    const startY = Math.round((maxColumnHeight - colHeight) / 2)
    const x = colIndex * (LINEAGE_NODE_WIDTH + COLUMN_GAP)

    colNodes.forEach((node, rowIndex) => {
      const y = startY + rowIndex * (LINEAGE_NODE_HEIGHT + ROW_GAP)
      positions.set(node.slug, { x, y })
      if (y + LINEAGE_NODE_HEIGHT > maxBottomY) {
        maxBottomY = y + LINEAGE_NODE_HEIGHT
      }
    })
  }

  return { positions, columnBySlug, maxBottomY }
}
