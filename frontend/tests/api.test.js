/**
 * API 模块单元测试
 * 测试API请求和错误处理
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import api, { login, getStudyStats } from '@/api/index'

// Mock Element Plus
vi.mock('element-plus', () => ({
  ElMessage: vi.fn()
}))

// Mock router
vi.mock('@/router', () => ({
  default: {
    currentRoute: {
      value: { path: '/dashboard' }
    },
    push: vi.fn()
  }
}))

// Mock user store
vi.mock('@/stores/user', () => ({
  useUserStore: () => ({
    logout: vi.fn()
  })
}))

describe('API 模块', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('请求拦截器', () => {
    it('应该在有token时添加Authorization头', async () => {
      localStorage.setItem('token', 'test-token')
      
      // 创建一个mock adapter来捕获请求
      const mockAdapter = vi.fn().mockResolvedValue({
        data: { success: true },
        status: 200,
        statusText: 'OK',
        headers: {},
        config: {}
      })
      
      // 临时替换adapter
      api.defaults.adapter = mockAdapter
      
      await api.get('/test')
      
      // 验证adapter被调用且包含Authorization头
      expect(mockAdapter).toHaveBeenCalled()
      const config = mockAdapter.mock.calls[0][0]
      expect(config.headers.Authorization).toBe('Bearer test-token')
    })

    it('应该在无token时不添加Authorization头', async () => {
      const mockAdapter = vi.fn().mockResolvedValue({
        data: { success: true },
        status: 200,
        statusText: 'OK',
        headers: {},
        config: {}
      })
      
      api.defaults.adapter = mockAdapter
      
      await api.get('/test')
      
      const config = mockAdapter.mock.calls[0][0]
      expect(config.headers.Authorization).toBeUndefined()
    })
  })

  describe('响应拦截器 - 成功响应', () => {
    it('应该返回response.data', async () => {
      const mockAdapter = vi.fn().mockResolvedValue({
        data: { message: 'success', data: { id: 1 } },
        status: 200,
        statusText: 'OK',
        headers: {},
        config: {}
      })
      
      api.defaults.adapter = mockAdapter
      
      const result = await api.get('/test')
      
      expect(result).toEqual({ message: 'success', data: { id: 1 } })
    })
  })

  describe('响应拦截器 - 错误处理', () => {
    it('应该处理401 Unauthorized错误', async () => {
      const mockAdapter = vi.fn().mockRejectedValue({
        response: {
          status: 401,
          data: { detail: 'Token已过期' }
        },
        config: { url: '/test', method: 'GET' },
        message: 'Unauthorized'
      })
      
      api.defaults.adapter = mockAdapter
      localStorage.setItem('token', 'invalid-token')
      
      try {
        await api.get('/test')
      } catch (error) {
        // 验证错误提示
        expect(ElMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            message: '登录已过期，请重新登录',
            type: 'warning'
          })
        )
        
        // 验证token被清除
        expect(localStorage.getItem('token')).toBeNull()
      }
    })

    it('应该处理403 Forbidden错误', async () => {
      const mockAdapter = vi.fn().mockRejectedValue({
        response: {
          status: 403,
          data: { detail: '权限不足' }
        },
        config: { url: '/admin', method: 'GET' },
        message: 'Forbidden'
      })
      
      api.defaults.adapter = mockAdapter
      
      try {
        await api.get('/admin')
      } catch (error) {
        expect(ElMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            message: '权限不足，无法执行此操作',
            type: 'warning'
          })
        )
      }
    })

    it('应该处理404 Not Found错误', async () => {
      const mockAdapter = vi.fn().mockRejectedValue({
        response: {
          status: 404,
          data: { detail: '知识点不存在' }
        },
        config: { url: '/knowledge/999', method: 'GET' },
        message: 'Not Found'
      })
      
      api.defaults.adapter = mockAdapter
      
      try {
        await api.get('/knowledge/999')
      } catch (error) {
        expect(ElMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            message: '请求的资源不存在',
            type: 'info'
          })
        )
      }
    })

    it('应该处理422 Validation错误', async () => {
      const mockAdapter = vi.fn().mockRejectedValue({
        response: {
          status: 422,
          data: {
            detail: [
              { loc: ['body', 'username'], msg: '用户名太短', type: 'value_error' },
              { loc: ['body', 'email'], msg: '邮箱格式错误', type: 'value_error' }
            ]
          }
        },
        config: { url: '/users', method: 'POST' },
        message: 'Validation Error'
      })
      
      api.defaults.adapter = mockAdapter
      
      try {
        await api.post('/users', { username: 'ab', email: 'invalid' })
      } catch (error) {
        expect(ElMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            message: '用户名太短；邮箱格式错误',
            type: 'warning'
          })
        )
      }
    })

    it('应该处理500 Server Error', async () => {
      const mockAdapter = vi.fn().mockRejectedValue({
        response: {
          status: 500,
          data: { detail: '数据库连接失败' }
        },
        config: { url: '/test', method: 'GET' },
        message: 'Internal Server Error'
      })
      
      api.defaults.adapter = mockAdapter
      
      try {
        await api.get('/test')
      } catch (error) {
        expect(ElMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            message: '服务器错误，请稍后重试',
            type: 'error'
          })
        )
      }
    })

    it('应该处理网络错误（无响应）', async () => {
      const mockAdapter = vi.fn().mockRejectedValue({
        response: undefined,
        config: { url: '/test', method: 'GET' },
        message: 'Network Error'
      })
      
      api.defaults.adapter = mockAdapter
      
      try {
        await api.get('/test')
      } catch (error) {
        expect(ElMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            message: '网络连接失败，请检查网络设置',
            type: 'error'
          })
        )
      }
    })

    it('应该处理未知错误', async () => {
      const mockAdapter = vi.fn().mockRejectedValue({
        response: {
          status: 418,
          data: { detail: '未知错误' }
        },
        config: { url: '/test', method: 'GET' },
        message: "I'm a teapot"
      })
      
      api.defaults.adapter = mockAdapter
      
      try {
        await api.get('/test')
      } catch (error) {
        expect(ElMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            message: '未知错误',
            type: 'error'
          })
        )
      }
    })
  })

  describe('API 接口函数', () => {
    describe('login', () => {
      it('应该调用正确的登录接口', async () => {
        const mockAdapter = vi.fn().mockResolvedValue({
          data: {
            token: 'mock-token',
            user: { id: 1, username: 'test', role: 'student' }
          },
          status: 200,
          statusText: 'OK',
          headers: {},
          config: {}
        })
        
        api.defaults.adapter = mockAdapter
        
        const result = await login({ username: 'test', password: '123456' })
        
        expect(mockAdapter).toHaveBeenCalled()
        const config = mockAdapter.mock.calls[0][0]
        expect(config.method).toBe('post')
        expect(config.url).toBe('/users/login')
        expect(JSON.parse(config.data)).toEqual({ username: 'test', password: '123456' })
      })

      it('应该返回登录结果', async () => {
        const mockData = {
          token: 'mock-token',
          user: { id: 1, username: 'test', role: 'student' }
        }
        
        const mockAdapter = vi.fn().mockResolvedValue({
          data: mockData,
          status: 200,
          statusText: 'OK',
          headers: {},
          config: {}
        })
        
        api.defaults.adapter = mockAdapter
        
        const result = await login({ username: 'test', password: '123456' })
        
        expect(result).toEqual(mockData)
      })
    })

    describe('getStudyStats', () => {
      it('应该调用正确的统计接口', async () => {
        const mockAdapter = vi.fn().mockResolvedValue({
          data: {
            total_knowledge: 10,
            total_feynman: 5,
            total_reviews: 20,
            total_wrong: 3
          },
          status: 200,
          statusText: 'OK',
          headers: {},
          config: {}
        })
        
        api.defaults.adapter = mockAdapter
        
        const result = await getStudyStats(1)
        
        expect(mockAdapter).toHaveBeenCalled()
        const config = mockAdapter.mock.calls[0][0]
        expect(config.method).toBe('get')
        expect(config.url).toBe('/study-stats/1')
      })

      it('应该返回统计数据', async () => {
        const mockData = {
          total_knowledge: 10,
          total_feynman: 5,
          total_reviews: 20,
          total_wrong: 3
        }
        
        const mockAdapter = vi.fn().mockResolvedValue({
          data: mockData,
          status: 200,
          statusText: 'OK',
          headers: {},
          config: {}
        })
        
        api.defaults.adapter = mockAdapter
        
        const result = await getStudyStats(1)
        
        expect(result).toEqual(mockData)
      })
    })
  })

  describe('错误日志', () => {
    it('应该记录错误日志', async () => {
      const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
      
      const mockAdapter = vi.fn().mockRejectedValue({
        response: {
          status: 500,
          data: { detail: '服务器错误' }
        },
        config: { url: '/test', method: 'POST' },
        message: 'Server Error'
      })
      
      api.defaults.adapter = mockAdapter
      
      try {
        await api.post('/test', { data: 'test' })
      } catch (error) {
        expect(consoleErrorSpy).toHaveBeenCalledWith(
          'API请求失败:',
          expect.objectContaining({
            url: '/test',
            method: 'POST',
            status: 500,
            message: '服务器错误'
          })
        )
      }
      
      consoleErrorSpy.mockRestore()
    })
  })
})
