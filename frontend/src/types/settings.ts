export interface NotificationSettingsOut {
  webhook_url: string
  webhook_type: 'auto' | 'feishu' | 'wecom' | 'bark' | 'generic'
  webhook_events: string[]
  default_proxy?: string
  openai_api_key?: string
  quota_yield_threshold: number
}
