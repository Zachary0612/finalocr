import dayjs from 'dayjs'
import utc from 'dayjs/plugin/utc'

dayjs.extend(utc)

/**
 * 格式化服务端返回的 UTC 时间戳为本地时间。
 * 后端 isoformat() 不带时区后缀，需显式按 UTC 解析再转本地。
 */
export function formatDateTime(val, fmt = 'YYYY-MM-DD HH:mm') {
  if (!val) return '-'
  return dayjs.utc(val).local().format(fmt)
}
