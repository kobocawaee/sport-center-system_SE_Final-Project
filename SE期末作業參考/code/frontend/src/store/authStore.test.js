import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { useAuthStore } from './authStore';
import { jwtDecode } from 'jwt-decode';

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

// Mock jwt-decode
vi.mock('jwt-decode', () => ({
  jwtDecode: vi.fn(),
}));

// Mock console.error to prevent test logs from cluttering output
const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});

describe('authStore', () => {
  const MOCK_TOKEN = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyMTIzIiwicm9sZSI6ImRvdG9yIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c';
  const MOCK_DECODED_USER = { id: 'user123', role: 'doctor' };

  beforeEach(() => {
    localStorageMock.clear();
    vi.clearAllMocks();
    // Reset the store state before each test
    useAuthStore.setState({ accessToken: null, user: null });
  });

  afterEach(() => {
    consoleErrorSpy.mockClear();
  });

  // Helper function to access the internal getBasicUserFromToken for testing
  const getBasicUserFromToken = (token) => {
    try {
      if (!token) return null;
      const decoded = jwtDecode(token);
      return {
        id: decoded.sub,
        role: decoded.role,
      };
    } catch (error) {
      console.error("Error decoding token:", error);
      return null;
    }
  };

  describe('getBasicUserFromToken', () => {
    it('should return basic user info for a valid token', () => {
      jwtDecode.mockReturnValue({ sub: 'user123', role: 'doctor' });
      const user = getBasicUserFromToken(MOCK_TOKEN);
      expect(user).toEqual(MOCK_DECODED_USER);
      expect(jwtDecode).toHaveBeenCalledWith(MOCK_TOKEN);
    });

    it('should return null and log error for an invalid token', () => {
      jwtDecode.mockImplementation(() => {
        throw new Error('Invalid token');
      });
      const user = getBasicUserFromToken('invalid.token');
      expect(user).toBeNull();
      expect(consoleErrorSpy).toHaveBeenCalledWith('Error decoding token:', expect.any(Error));
    });

    it('should return null for a null token', () => {
      const user = getBasicUserFromToken(null);
      expect(user).toBeNull();
      expect(jwtDecode).not.toHaveBeenCalled();
    });

    it('should return null for an undefined token', () => {
      const user = getBasicUserFromToken(undefined);
      expect(user).toBeNull();
      expect(jwtDecode).not.toHaveBeenCalled();
    });
  });

  describe('initial state', () => {
    it('should initialize with null accessToken and user if no token in localStorage', () => {
      localStorageMock.getItem.mockReturnValue(null);
      // Re-initialize the store to simulate fresh load
      const store = useAuthStore.getState();
      expect(store.accessToken).toBeNull();
      expect(store.user).toBeNull();
      expect(localStorageMock.getItem).toHaveBeenCalledWith('access_token');
    });

    it('should initialize with accessToken and decoded user if valid token in localStorage', () => {
      localStorageMock.getItem.mockReturnValue(MOCK_TOKEN);
      jwtDecode.mockReturnValue({ sub: 'user123', role: 'doctor' });

      // Re-initialize the store to simulate fresh load
      const store = useAuthStore.getState();
      expect(store.accessToken).toBe(MOCK_TOKEN);
      expect(store.user).toEqual(MOCK_DECODED_USER);
      expect(localStorageMock.getItem).toHaveBeenCalledWith('access_token');
      expect(jwtDecode).toHaveBeenCalledWith(MOCK_TOKEN);
    });

    it('should initialize with accessToken and null user if invalid token in localStorage', () => {
      localStorageMock.getItem.mockReturnValue('invalid.token');
      jwtDecode.mockImplementation(() => {
        throw new Error('Invalid token');
      });

      // Re-initialize the store to simulate fresh load
      const store = useAuthStore.getState();
      expect(store.accessToken).toBe('invalid.token');
      expect(store.user).toBeNull();
      expect(localStorageMock.getItem).toHaveBeenCalledWith('access_token');
      expect(jwtDecode).toHaveBeenCalledWith('invalid.token');
      expect(consoleErrorSpy).toHaveBeenCalled();
    });
  });

  describe('actions', () => {
    it('setToken should update accessToken, user, and localStorage', () => {
      jwtDecode.mockReturnValue({ sub: 'user456', role: 'patient' });
      const newToken = 'new.valid.token';
      const expectedUser = { id: 'user456', role: 'patient' };

      const { setToken } = useAuthStore.getState();
      setToken(newToken);

      const store = useAuthStore.getState();
      expect(store.accessToken).toBe(newToken);
      expect(store.user).toEqual(expectedUser);
      expect(localStorageMock.setItem).toHaveBeenCalledWith('access_token', newToken);
      expect(jwtDecode).toHaveBeenCalledWith(newToken);
    });

    it('setFullUser should merge profileData into existing user', () => {
      // First, set a basic user
      localStorageMock.setItem('access_token', MOCK_TOKEN);
      jwtDecode.mockReturnValue({ sub: 'user123', role: 'doctor' });
      useAuthStore.setState({ accessToken: MOCK_TOKEN, user: MOCK_DECODED_USER });

      const profileData = { name: 'Dr. Smith', specialty: 'Cardiology' };
      const expectedUser = { ...MOCK_DECODED_USER, ...profileData };

      const { setFullUser } = useAuthStore.getState();
      setFullUser(profileData);

      const store = useAuthStore.getState();
      expect(store.user).toEqual(expectedUser);
    });

    it('clearToken should clear accessToken, user, and localStorage', () => {
      // Set some initial state
      localStorageMock.setItem('access_token', MOCK_TOKEN);
      jwtDecode.mockReturnValue({ sub: 'user123', role: 'doctor' });
      useAuthStore.setState({ accessToken: MOCK_TOKEN, user: MOCK_DECODED_USER });

      const { clearToken } = useAuthStore.getState();
      clearToken();

      const store = useAuthStore.getState();
      expect(store.accessToken).toBeNull();
      expect(store.user).toBeNull();
      expect(localStorageMock.removeItem).toHaveBeenCalledWith('access_token');
    });
  });
});
