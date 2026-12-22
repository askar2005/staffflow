import { apiClient } from '@/services/api'
import type {
  LaboratoryEquipmentItem,
  LaboratoryItem,
  PaginatedResponse,
  RoomItem,
  RoomType,
} from '@/types/api'

export interface RoomPayload {
  code: string
  name: string
  room_type: RoomType
  building_name: string
  floor: string
  capacity: number
  facilities: string[]
  description?: string | null
  is_active: boolean
}

export interface LaboratoryPayload {
  code: string
  name: string
  room_type: RoomType
  building_name: string
  floor: string
  lab_type: string
  computer_count: number
  operating_systems?: string | null
  software_availability: string[]
  internet_available: boolean
  installed_tools: string[]
  max_student_capacity: number
  available_facilities: string[]
  equipment_details?: string | null
  description?: string | null
  is_active: boolean
  equipment_items: Omit<LaboratoryEquipmentItem, 'id'>[]
}

export const roomService = {
  async listRooms(params: {
    search?: string
    room_type?: RoomType | ''
    building_name?: string
    min_capacity?: number | ''
    is_active?: boolean | ''
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<RoomItem>> {
    const { data } = await apiClient.get<PaginatedResponse<RoomItem>>('/rooms', {
      params: {
        search: params.search || undefined,
        room_type: params.room_type || undefined,
        building_name: params.building_name || undefined,
        min_capacity: params.min_capacity === '' ? undefined : params.min_capacity,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 10,
      },
    })
    return data
  },

  async createRoom(payload: RoomPayload): Promise<RoomItem> {
    const { data } = await apiClient.post<RoomItem>('/rooms', payload)
    return data
  },

  async updateRoom(id: string, payload: Partial<RoomPayload>): Promise<RoomItem> {
    const { data } = await apiClient.put<RoomItem>(`/rooms/${id}`, payload)
    return data
  },

  async deleteRoom(id: string): Promise<void> {
    await apiClient.delete(`/rooms/${id}`)
  },

  async listLabs(params: {
    search?: string
    lab_type?: string
    building_name?: string
    min_capacity?: number | ''
    facility?: string
    is_active?: boolean | ''
    page?: number
    page_size?: number
  }): Promise<PaginatedResponse<LaboratoryItem>> {
    const { data } = await apiClient.get<PaginatedResponse<LaboratoryItem>>('/labs', {
      params: {
        search: params.search || undefined,
        lab_type: params.lab_type || undefined,
        building_name: params.building_name || undefined,
        min_capacity: params.min_capacity === '' ? undefined : params.min_capacity,
        facility: params.facility || undefined,
        is_active: params.is_active === '' ? undefined : params.is_active,
        page: params.page ?? 1,
        page_size: params.page_size ?? 10,
      },
    })
    return data
  },

  async getLab(id: string): Promise<LaboratoryItem> {
    const { data } = await apiClient.get<LaboratoryItem>(`/labs/${id}`)
    return data
  },

  async createLab(payload: LaboratoryPayload): Promise<LaboratoryItem> {
    const { data } = await apiClient.post<LaboratoryItem>('/labs', payload)
    return data
  },

  async updateLab(id: string, payload: Partial<LaboratoryPayload>): Promise<LaboratoryItem> {
    const { data } = await apiClient.put<LaboratoryItem>(`/labs/${id}`, payload)
    return data
  },

  async deleteLab(id: string): Promise<void> {
    await apiClient.delete(`/labs/${id}`)
  },
}
