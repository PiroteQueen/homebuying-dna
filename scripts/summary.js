/**
 * [INPUT]: 已校验的公开规格行、浏览器 Canvas 与网页设计令牌
 * [OUTPUT]: renderSummaryCardPng 返回 1080px 宽的 PNG 数据地址
 * [POS]: 购房 DNA 规格单的绘制层，由 render_card.py 离线加载
 * [PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
 */

const INK = '#3D3D38'
const semanticColors = {
  background: '#F4EFE0', surface: '#FAF7EC', border: 'rgba(26, 26, 26, 0.08)',
  textPrimary: '#1A1A1A', textSecondary: '#6B695E', textMuted: '#8C8A80',
}
const fontFamily = {
  display: "'Instrument Serif', Georgia, 'Times New Roman', serif",
  sans: "'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif",
}
const WEIGHT_DIMENSIONS = [
  { key: 0, label: '户型空间', color: '#1A2E1A' },
  { key: 1, label: '周边配套', color: '#2E4530' },
  { key: 2, label: '区位通勤', color: INK },
  { key: 3, label: '小区环境', color: '#8C8A80' },
]

const SANS_STACK = `"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", ${fontFamily.sans}`
const DISPLAY_STACK = `${fontFamily.display}, "PingFang SC", "Songti SC", serif`

function wrapText(
  ctx,
  text,
  maxWidth,
) {
  const paragraphs = text.split('\n')
  const lines = []

  for (const para of paragraphs) {
    if (!para) {
      lines.push('')
      continue
    }
    let current = ''
    for (const ch of para) {
      const next = current + ch
      if (ctx.measureText(next).width > maxWidth && current.length > 0) {
        lines.push(current)
        current = ch
      } else {
        current = next
      }
    }
    if (current) lines.push(current)
  }

  return lines.length > 0 ? lines : ['']
}

function drawRoundedRect(
  ctx,
  x,
  y,
  w,
  h,
  r,
) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function drawHairline(ctx, x1, x2, y) {
  ctx.strokeStyle = semanticColors.border
  ctx.lineWidth = 1
  ctx.beginPath()
  ctx.moveTo(x1, y)
  ctx.lineTo(x2, y)
  ctx.stroke()
}

/**
 * 建筑规格单风格 2x 高清（1080px 宽）小结图 PNG：
 * 对齐 Notion / 经纪人需求规格单：基本盘与资金 → 四维权重分配 → 四维硬规格明细 → 明确不要（一票否决）→ 可放宽项 → 空间参考思路。
 */
function renderSummaryCardPng(data) {
  const W = 540
  const SCALE = 2
  const OUTER_PAD = 28
  const CARD_X = OUTER_PAD
  const CARD_W = W - OUTER_PAD * 2
  const PAD_X = 30
  const CONTENT_X = CARD_X + PAD_X
  const CONTENT_W = CARD_W - PAD_X * 2
  const LABEL_W = 66
  const VAL_X = CONTENT_X + LABEL_W + 10
  const VAL_W = CONTENT_W - LABEL_W - 10

  const measureCanvas = document.createElement('canvas')
  const mctx = measureCanvas.getContext('2d')
  if (!mctx) {
    throw new Error('当前浏览器不支持 Canvas 导出')
  }

  const specBlocks = WEIGHT_DIMENSIONS.map(({ key, label, color }) => ({
    title: label, color, weight: data.weights[key], rows: data.blocks[key],
  })).filter(block => block.rows.length)

  // 1. 基本盘与资金行
  const basicRows = []
  const fundingText = data.budget || ''
  if (fundingText) basicRows.push({ label: '资金基准', value: fundingText })
  const purposeText = data.overview || ''
  if (purposeText) basicRows.push({ label: '购房诉求', value: purposeText })

  mctx.font = `500 12.5px ${SANS_STACK}`
  const measuredBasic = basicRows.map((row) => ({
    label: row.label,
    lines: wrapText(mctx, row.value, VAL_W),
  }))
  const basicH =
    measuredBasic.length > 0
      ? 26 +
        measuredBasic.reduce((acc, r) => acc + r.lines.length * 19 + 8, 0) +
        14
      : 0

  // 2. 四维权重区
  mctx.font = `400 11.5px ${SANS_STACK}`
  const reasonLines = data.reason
    ? wrapText(mctx, `依据：${data.reason}`, CONTENT_W)
    : []
  const weightsH =
    24 + 54 + 22 + (reasonLines.length > 0 ? reasonLines.length * 18 + 10 : 0) + 18

  // 3. 四维硬规格明细区（对齐经纪人规格单）
  mctx.font = `400 12.5px ${SANS_STACK}`
  const measuredSpecBlocks = specBlocks.map((block) => {
    const rows = block.rows.map((r) => ({
      label: r.label,
      lines: wrapText(mctx, r.value, VAL_W),
    }))
    const blockH =
      26 + rows.reduce((acc, r) => acc + r.lines.length * 19 + 7, 0) + 14
    return { ...block, measuredRows: rows, blockH }
  })
  const specsTotalH = measuredSpecBlocks.reduce((acc, b) => acc + b.blockH, 0)

  // 4. 明确不要（一票否决）
  mctx.font = `400 12.5px ${SANS_STACK}`
  const redLinesList = data.redLines.filter(Boolean)
  const redLineBlocks = redLinesList.map((item) => wrapText(mctx, item, CONTENT_W - 22))
  const redLinesH =
    redLinesList.length > 0
      ? 26 + redLineBlocks.reduce((acc, lines) => acc + lines.length * 19 + 7, 0) + 14
      : 0

  // 5. 可放宽项
  const acceptText = data.acceptables.filter(Boolean).join('　·　')
  const acceptLines = acceptText ? wrapText(mctx, acceptText, CONTENT_W) : []
  const acceptH = acceptLines.length > 0 ? 26 + acceptLines.length * 19 + 16 : 0

  // 6. 附 · 空间参考思路（严格置于最末）
  mctx.font = `400 12px ${SANS_STACK}`
  const solutionsList = (data.solutions || []).filter(Boolean)
  const solutionBlocks = solutionsList.map((item) => wrapText(mctx, `· ${item}`, CONTENT_W))
  const solutionsH =
    solutionsList.length > 0
      ? 26 + solutionBlocks.reduce((acc, lines) => acc + lines.length * 18 + 6, 0) + 14
      : 0

  const headerH = 80
  const footerH = 44

  const cardH =
    headerH + basicH + weightsH + specsTotalH + redLinesH + acceptH + solutionsH + footerH
  const H = cardH + OUTER_PAD * 2

  const canvas = document.createElement('canvas')
  if (H * SCALE > 10000) throw new Error('规格单过长，请精简条件')
  canvas.width = W * SCALE
  canvas.height = H * SCALE
  const ctx = canvas.getContext('2d')
  if (!ctx) {
    throw new Error('无法初始化 Canvas 上下文')
  }
  ctx.scale(SCALE, SCALE)

  // ---- 奶油色衬底 ----
  ctx.fillStyle = semanticColors.background
  ctx.fillRect(0, 0, W, H)

  // ---- 圆角纸面 ----
  drawRoundedRect(ctx, CARD_X, OUTER_PAD, CARD_W, cardH, 16)
  ctx.fillStyle = semanticColors.surface
  ctx.fill()
  ctx.lineWidth = 1
  ctx.strokeStyle = semanticColors.border
  ctx.stroke()

  let y = OUTER_PAD

  // ── 规格单抬头 ──────────────────────────────────────────────
  ctx.fillStyle = semanticColors.textMuted
  ctx.font = `500 10.5px ${SANS_STACK}`
  ctx.fillText('ROOTING LAB  ·  HOUSING DNA SPEC', CONTENT_X, y + 30)

  const today = new Date()
  const dateStr = `${today.getFullYear()}.${String(today.getMonth() + 1).padStart(2, '0')}.${String(today.getDate()).padStart(2, '0')}`
  const dateW = ctx.measureText(dateStr).width
  ctx.fillText(dateStr, CONTENT_X + CONTENT_W - dateW, y + 30)

  ctx.fillStyle = semanticColors.textPrimary
  ctx.font = `400 23px ${DISPLAY_STACK}`
  ctx.fillText('购房 DNA 需求规格单', CONTENT_X, y + 63)

  y += headerH
  drawHairline(ctx, CARD_X, CARD_X + CARD_W, y)

  // ── 基本盘与资金 ──────────────────────────────────────────────────
  if (measuredBasic.length > 0) {
    ctx.fillStyle = 'rgba(244, 239, 224, 0.45)'
    ctx.fillRect(CARD_X + 1, y + 1, CARD_W - 2, basicH - 2)

    ctx.fillStyle = semanticColors.textMuted
    ctx.font = `500 10.5px ${SANS_STACK}`
    ctx.fillText('基本盘与资金', CONTENT_X, y + 22)

    let by = y + 44
    for (const row of measuredBasic) {
      ctx.fillStyle = semanticColors.textMuted
      ctx.font = `400 12px ${SANS_STACK}`
      ctx.fillText(row.label, CONTENT_X, by)

      ctx.fillStyle = semanticColors.textPrimary
      ctx.font = `500 12.5px ${SANS_STACK}`
      row.lines.forEach((line, idx) => {
        ctx.fillText(line, VAL_X, by + idx * 19)
      })
      by += row.lines.length * 19 + 8
    }

    y += basicH
    drawHairline(ctx, CARD_X, CARD_X + CARD_W, y)
  }

  // ── 四维权重分配（4 列建筑级数字读数 + 单条四段比例尺） ─────────────
  ctx.fillStyle = semanticColors.textMuted
  ctx.font = `500 10.5px ${SANS_STACK}`
  ctx.fillText('四维权重分配  ·  100%', CONTENT_X, y + 24)

  const colW = CONTENT_W / 4
  const metricTop = y + 38

  WEIGHT_DIMENSIONS.forEach((dim, idx) => {
    const cx = CONTENT_X + idx * colW
    if (idx > 0) {
      ctx.strokeStyle = semanticColors.border
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(cx, metricTop)
      ctx.lineTo(cx, metricTop + 42)
      ctx.stroke()
    }
    const padLeft = idx === 0 ? 0 : 12
    const val = data.weights[dim.key]

    ctx.fillStyle = semanticColors.textPrimary
    ctx.font = `400 24px ${DISPLAY_STACK}`
    const numStr = `${val}`
    ctx.fillText(numStr, cx + padLeft, metricTop + 22)
    const numW = ctx.measureText(numStr).width

    ctx.fillStyle = semanticColors.textMuted
    ctx.font = `400 11px ${SANS_STACK}`
    ctx.fillText('%', cx + padLeft + numW + 2, metricTop + 21)

    ctx.fillStyle = dim.color
    ctx.beginPath()
    ctx.arc(cx + padLeft + 3, metricTop + 37, 2.5, 0, Math.PI * 2)
    ctx.fill()

    ctx.fillStyle = semanticColors.textSecondary
    ctx.font = `400 11.5px ${SANS_STACK}`
    ctx.fillText(dim.label, cx + padLeft + 10, metricTop + 40)
  })

  // 四段权重比例尺
  const barY = metricTop + 56
  const barH = 6
  const gap = 3
  let segX = CONTENT_X
  const activeCount = WEIGHT_DIMENSIONS.filter((d) => data.weights[d.key] > 0).length
  const usableW = CONTENT_W - Math.max(0, activeCount - 1) * gap

  WEIGHT_DIMENSIONS.forEach((dim) => {
    const val = data.weights[dim.key]
    if (val <= 0) return
    const segW = Math.max(4, (usableW * val) / 100)
    drawRoundedRect(ctx, segX, barY, segW, barH, 3)
    ctx.fillStyle = dim.color
    ctx.fill()
    segX += segW + gap
  })

  if (reasonLines.length > 0) {
    ctx.fillStyle = semanticColors.textSecondary
    ctx.font = `400 11.5px ${SANS_STACK}`
    reasonLines.forEach((line, idx) => {
      ctx.fillText(line, CONTENT_X, barY + 24 + idx * 18)
    })
  }

  y += weightsH

  // ── 四维硬规格明细（逐项对齐经纪人规格单） ────────────────────────
  for (const block of measuredSpecBlocks) {
    drawHairline(ctx, CARD_X, CARD_X + CARD_W, y)

    // 分项色点与权重
    ctx.fillStyle = block.color
    ctx.beginPath()
    ctx.arc(CONTENT_X + 3.5, y + 20, 3, 0, Math.PI * 2)
    ctx.fill()

    ctx.fillStyle = semanticColors.textPrimary
    ctx.font = `500 12px ${SANS_STACK}`
    ctx.fillText(`【${block.weight}%】${block.title}`, CONTENT_X + 12, y + 24)

    let sy = y + 46
    for (const row of block.measuredRows) {
      ctx.fillStyle = semanticColors.textMuted
      ctx.font = `400 12px ${SANS_STACK}`
      ctx.fillText(row.label, CONTENT_X, sy)

      ctx.fillStyle = semanticColors.textPrimary
      ctx.font = `400 12.5px ${SANS_STACK}`
      row.lines.forEach((line, idx) => {
        ctx.fillText(line, VAL_X, sy + idx * 19)
      })
      sy += row.lines.length * 19 + 7
    }

    y += block.blockH
  }

  // ── 明确不要（一票否决） ──────────────────────────────────────────
  if (redLinesList.length > 0) {
    drawHairline(ctx, CARD_X, CARD_X + CARD_W, y)

    ctx.fillStyle = semanticColors.textMuted
    ctx.font = `500 10.5px ${SANS_STACK}`
    ctx.fillText('明确不要  ·  一票否决', CONTENT_X, y + 24)

    let ry = y + 46
    redLineBlocks.forEach((lines) => {
      ctx.fillStyle = INK
      ctx.font = `500 12.5px ${SANS_STACK}`
      ctx.fillText('×', CONTENT_X + 2, ry)

      ctx.fillStyle = semanticColors.textPrimary
      ctx.font = `400 12.5px ${SANS_STACK}`
      lines.forEach((line, lineIdx) => {
        ctx.fillText(line, CONTENT_X + 20, ry + lineIdx * 19)
      })
      ry += lines.length * 19 + 7
    })

    y += redLinesH
  }

  // ── 可放宽项 ─────────────────────────────────────────────────────
  if (acceptLines.length > 0) {
    drawHairline(ctx, CARD_X, CARD_X + CARD_W, y)

    ctx.fillStyle = semanticColors.textMuted
    ctx.font = `500 10.5px ${SANS_STACK}`
    ctx.fillText('可放宽项  ·  换性价比', CONTENT_X, y + 24)

    ctx.fillStyle = INK
    ctx.font = `400 12.5px ${SANS_STACK}`
    acceptLines.forEach((line, idx) => {
      ctx.fillText(line, CONTENT_X, y + 46 + idx * 19)
    })

    y += acceptH
  }

  // ── 附 · 空间参考思路（严格置于最末） ─────────────────────────────
  if (solutionsList.length > 0) {
    drawHairline(ctx, CARD_X, CARD_X + CARD_W, y)
    ctx.fillStyle = 'rgba(244, 239, 224, 0.35)'
    ctx.fillRect(CARD_X + 1, y + 1, CARD_W - 2, solutionsH - 2)

    ctx.fillStyle = semanticColors.textMuted
    ctx.font = `500 10.5px ${SANS_STACK}`
    ctx.fillText('附  ·  空间参考思路', CONTENT_X, y + 24)

    let sy = y + 45
    ctx.fillStyle = semanticColors.textSecondary
    ctx.font = `400 12px ${SANS_STACK}`
    solutionBlocks.forEach((lines) => {
      lines.forEach((line, lineIdx) => {
        ctx.fillText(line, CONTENT_X, sy + lineIdx * 18)
      })
      sy += lines.length * 18 + 6
    })

    y += solutionsH
  }

  // ── 原版页脚 ──────────────────────────────────────────────
  drawHairline(ctx, CARD_X, CARD_X + CARD_W, y)
  ctx.fillStyle = semanticColors.textMuted
  ctx.font = `400 11px ${SANS_STACK}`
  ctx.fillText('Rooting Lab  ·  购房 DNA 探查', CONTENT_X, y + 26)

  const urlText = 'rootinglab.hanxue.xyz/dna'
  const urlW = ctx.measureText(urlText).width
  ctx.fillText(urlText, CONTENT_X + CONTENT_W - urlW, y + 26)

  return canvas.toDataURL('image/png')
}
