import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import axios from 'axios';
import api from './axios'; // Import the configured axios instance

// Mock localStorage
const localStorageMock = (() => {
  let store = {};
  return {
    getItem: vi.fn((key) => store[key] || null),
    setItem: vi.fn((key, value) => {
      store[key] = value.toString();
    }),
    clear: vi.fn(() => {
      store = {};
    }),
    removeItem: vi.fn((key) => {
      delete store[key];
    }),
  };
})();

Object.defineProperty(window, 'localStorage', { value: localStorageMock });

// Mock the actual axios module to prevent real HTTP requests
vi.mock('axios', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    create: vi.fn(() => ({
      ...actual.create(), // Keep original methods like interceptors.request.use
      interceptors: {
        request: {
          use: vi.fn(),
          eject: vi.fn(),
        },
        response: {
          use: vi.fn(),
          eject: vi.fn(),
        },
      },
      get: vi.fn(),
      post: vi.fn(),
      put: vi.fn(),
      delete: vi.fn(),
      patch: vi.fn(),
    })),
  };
});

describe('api/axios.js', () => {
  let mockAxiosInstance;

  beforeEach(() => {
    // Reset mocks before each test
    localStorageMock.clear();
    vi.clearAllMocks();

    // Re-import api to ensure interceptors are re-applied to the mocked instance
    // This is a bit tricky with module mocks. A common pattern is to mock axios.create
    // and then ensure the interceptor is registered on that mock.
    // For this setup, we need to ensure the interceptor.request.use is called on the mocked instance.
    // The actual interceptor logic is inside the module, so we need to capture the handler.

    // Capture the interceptor handler that was registered
    const createMock = axios.create.mock.results[0]?.value;
    if (createMock) {
      mockAxiosInstance = createMock;
      // Find the request interceptor handler that was passed to .use()
      const requestInterceptorHandler = mockAxiosInstance.interceptors.request.use.mock.calls[0]?.[0];
      if (requestInterceptorHandler) {
        // Replace the actual api instance's interceptor with our captured handler
        // This allows us to manually call the interceptor handler in tests
        api.interceptors.request.use = vi.fn((handler) => {
          api._requestInterceptorHandler = handler;
        });
        api.interceptors.request.use(requestInterceptorHandler); // Re-register it
      }
    }
  });

  it('should have the correct baseURL configured', () => {
    // The baseURL is set during the axios.create call.
    // We need to inspect the arguments passed to axios.create.
    expect(axios.create).toHaveBeenCalledWith({
      baseURL: 'http://localhost:8000',
    });
  });

  describe('request interceptor', () => {
    it('should add Authorization header if token exists in localStorage', async () => {
      const mockToken = 'test_access_token';
      localStorageMock.setItem('access_token', mockToken);

      const config = { headers: {} };
      const processedConfig = await api._requestInterceptorHandler(config); // Manually call the captured handler

      expect(localStorageMock.getItem).toHaveBeenCalledWith('access_token');
      expect(processedConfig.headers.Authorization).toBe(`Bearer ${mockToken}`);
    });

    it('should not add Authorization header if no token exists in localStorage', async () => {
      localStorageMock.getItem.mockReturnValue(null); // Ensure no token

      const config = { headers: {} };
      const processedConfig = await api._requestInterceptorHandler(config); // Manually call the captured handler

      expect(localStorageMock.getItem).toHaveBeenCalledWith('access_token');
      expect(processedConfig.headers.Authorization).toBeUndefined();
    });

    it('should preserve existing headers', async () => {
      const mockToken = 'test_access_token';
      localStorageMock.setItem('access_token', mockToken);

      const config = { headers: { 'X-Custom-Header': 'value' } };
      const processedConfig = await api._requestInterceptorHandler(config);

      expect(processedConfig.headers['X-Custom-Header']).toBe('value');
      expect(processedConfig.headers.Authorization).toBe(`Bearer ${mockToken}`);
    });
  });
});
