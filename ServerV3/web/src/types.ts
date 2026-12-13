export type SortClass = "door1" | "door2" | "door3" | "reject" | "error";

export interface BasketCounts {
  door1: number;
  door2: number;
  door3: number;
}

export interface BasketCapacity {
  door1: number;
  door2: number;
  door3: number;
}

export type DoorClassMapping = Record<
  "door1" | "door2" | "door3",
  string | null
>;

export interface Basket {
  id: string;
  name?: string;
  location?: string;
  created_at?: number;
  last_seen?: number;
  fw_version?: string;
  ip?: string;
  rssi?: number;
  boot_count?: number;
  last_boot_id?: string;
  last_seq?: number;
  total_runtime_s?: number;
  uptime_s?: number;
  capacity_door1: number;
  capacity_door2: number;
  capacity_door3: number;
  count_door1: number;
  count_door2: number;
  count_door3: number;
  count_reject?: number;
  count_error?: number;
  last_item_class?: string | null;
  last_item_at?: number | null;
  online: boolean;
  is_online?: boolean;
  seconds_since_seen?: number;
  status?: string;
  fill_pct?: number;
  fill_door1?: number;
  fill_door2?: number;
  fill_door3?: number;
  door_mapping?: DoorClassMapping;
}

export interface FleetSummary {
  total_baskets: number;
  online_baskets: number;
  warning_full_baskets: number;
  items_today: number;
  server_time: number;
}

export interface HistoryPoint {
  timestamp: number;
  total: number;
  door1?: number;
  door2?: number;
  door3?: number;
}

export interface FleetEvent {
  kind: "sort" | "reject" | "boot" | "error";
  cls?: string;
  delta?: number;
  value?: number;
  ts?: number;
}

export interface SwitchState {
  pin: number;
  raw_level: number;
  pressed: boolean;
}

export interface DeviceInfo {
  reachable: boolean;
  host: string;
  status: any;
  duration_ms: number;
}

export interface ModelInfo {
  name: string;
  size_mb: number;
  classes: string[];
  is_default: boolean;
  is_loaded: boolean;
}

export interface BinConfig {
  basket_id: string;
  allowed_classes: string[];
  door_mapping: Record<string, string | null>;
  confidence_thresholds: Record<string, number>;
  default_threshold: number;
  model_name?: string;
  updated_at: number | null;
}
