export interface AssetColumn {
  id: number
  ordinal_position: number
  name: string
  data_type: string
  is_nullable: boolean
  is_primary_key: boolean
  description: string
}

export interface AssetLineageRef {
  id: number
  slug: string
  name: string
  schema_name: string
  asset_type: string
  domain: string
  relationship_type: string
  description: string
}

export interface AssetSummary {
  id: number
  slug: string
  name: string
  schema_name: string
  asset_type: string
  domain: string
  business_description: string
  owner: string
  source_system: string
  update_frequency: string
  tags: string[]
  is_synthetic: boolean
  column_count: number
  upstream_count: number
  downstream_count: number
  updated_at: string
}

export interface AssetDetail {
  id: number
  slug: string
  name: string
  schema_name: string
  asset_type: string
  domain: string
  technical_description: string
  business_description: string
  owner: string
  source_system: string
  update_frequency: string
  tags: string[]
  is_synthetic: boolean
  columns: AssetColumn[]
  upstream: AssetLineageRef[]
  downstream: AssetLineageRef[]
  created_at: string
  updated_at: string
}

export interface AssetListResponse {
  items: AssetSummary[]
  total: number
  domains: string[]
  asset_types: string[]
  is_synthetic_dataset: boolean
}

export interface AssetQueryParams {
  search?: string
  domain?: string
  asset_type?: string
}
