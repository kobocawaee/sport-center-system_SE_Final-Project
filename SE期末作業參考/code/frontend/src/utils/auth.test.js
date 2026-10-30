import { describe, it, expect, vi, afterEach } from 'vitest';
import { jwtDecode } from 'jwt-decode';
import { decodeToken } from './auth';

// Mock jwt-decode
vi.mock('jwt-decode', () => ({
  jwtDecode: vi.fn(),
}));

// Mock console.error to prevent test logs from cluttering output
const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});

describe('utils/auth.js', () => {
  const MOCK_TOKEN = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyMTIzIiwicm9sZSI6ImRvdG9yIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c';
  const MOCK_DECODED_PAYLOAD = { sub: 'user123', role: 'doctor', iat: 1516239022 };

  afterEach(() => {
    vi.clearAllMocks();
    consoleErrorSpy.mockClear();
  });

  it('should return decoded payload for a valid token', () => {
    jwtDecode.mockReturnValue(MOCK_DECODED_PAYLOAD);
    const payload = decodeToken(MOCK_TOKEN);
    expect(payload).toEqual(MOCK_DECODED_PAYLOAD);
    expect(jwtDecode).toHaveBeenCalledWith(MOCK_TOKEN);
    expect(consoleErrorSpy).not.toHaveBeenCalled();
  });

  it('should return null and log error for an invalid token', () => {
    jwtDecode.mockImplementation(() => {
      throw new Error('Invalid token');
    });
    const payload = decodeToken('invalid.token');
    expect(payload).toBeNull();
    expect(jwtDecode).toHaveBeenCalledWith('invalid.token');
    expect(consoleErrorSpy).toHaveBeenCalledWith('Error decoding token:', expect.any(Error));
  });

  it('should return null for a null token', () => {
    const payload = decodeToken(null);
    expect(payload).toBeNull();
    expect(jwtDecode).not.toHaveBeenCalled();
    expect(consoleErrorSpy).not.toHaveBeenCalled();
  });

  it('should return null for an undefined token', () => {
    const payload = decodeToken(undefined);
    expect(payload).toBeNull();
    expect(jwtDecode).not.toHaveBeenCalled();
    expect(consoleErrorSpy).not.toHaveBeenCalled();
  });
});
