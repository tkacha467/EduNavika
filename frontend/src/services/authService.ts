// Authentication and User Session Service

import { api, getCsrfCookie, notifyAuthLogoutStarted } from './api';
import { User, Role } from '../types';

const STORAGE_KEY_USER = 'edunavika_user';
const STORAGE_KEY_ROLE = 'edunavika_role';
const STORAGE_KEY_TOKEN = 'edunavika_token';
const STORAGE_KEY_ONBOARDED = 'edunavika_onboarded';

export const DEFAULT_STUDENT: User = {
  id: 'e09699dd-0c64-44cc-82ef-ab41a832e072',
  email: '',
  full_name: 'Student',
  name: 'Student',
  role: 'student',
  is_active: true,
  initials: 'ST',
  grade: 'Unassigned',
  grade_number: undefined,
  section: 'Science',
  school: 'Higher Secondary Science',
  roll: 'STU-2026-0001',
  joined: 'Today',
  streak: 0,
  weeklyGoal: 0,
  todayGoal: 0,
};

export const DEFAULT_TEACHER: User = {
  id: 'd95f6bf6-bfa9-421e-85d7-eae488519348',
  email: '',
  full_name: 'Faculty Reviewer',
  name: 'Faculty Reviewer',
  role: 'teacher',
  is_active: true,
  initials: 'FR',
  grade: 'Faculty',
  section: 'Science',
  school: 'EduNavika Faculty Workspace',
  subjects: 'Physics, Chemistry, Mathematics & Biology',
};

export class AuthService {
  private currentUser: User | null = null;
  private currentRole: Role = 'student';
  private inFlightLogout: Promise<{ serverRevoked: boolean }> | null = null;

  constructor() {
    this.loadSession();
    if (typeof window !== 'undefined') {
      window.addEventListener('edunavika:authExpired', () => {
        this.currentUser = null;
      });
    }
  }

  private loadSession() {
    if (typeof localStorage === 'undefined') return;
    const savedUser = localStorage.getItem(STORAGE_KEY_USER);
    const savedToken = localStorage.getItem(STORAGE_KEY_TOKEN);
    const savedRole = localStorage.getItem(STORAGE_KEY_ROLE) as Role | null;

    if (savedUser && savedToken) {
      try {
        this.currentUser = JSON.parse(savedUser);
      } catch {
        this.currentUser = null;
      }
    } else {
      this.currentUser = null;
    }
    if (savedRole && (savedRole === 'student' || savedRole === 'teacher' || savedRole === 'reviewer' || savedRole === 'admin')) {
      this.currentRole = savedRole;
    }
  }

  public setRole(role: Role) {
    this.currentRole = role;
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(STORAGE_KEY_ROLE, role);
    }
    if (this.currentUser) {
      this.currentUser.role = role;
      if (typeof localStorage !== 'undefined') {
        localStorage.setItem(STORAGE_KEY_USER, JSON.stringify(this.currentUser));
      }
    }
  }

  public getRole(): Role {
    if (this.currentUser && this.currentUser.role) {
      return this.currentUser.role;
    }
    return this.currentRole;
  }

  public getUser(): User | null {
    return this.currentUser;
  }

  public isAuthenticated(): boolean {
    if (this.currentUser === null) return false;
    if (typeof localStorage !== 'undefined') {
      const tok = localStorage.getItem(STORAGE_KEY_TOKEN);
      if (!tok) return false;
    }
    return true;
  }

  public updateUserContext(patch: Partial<User>): void {
    if (!this.currentUser) return;
    this.currentUser = { ...this.currentUser, ...patch };
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(STORAGE_KEY_USER, JSON.stringify(this.currentUser));
    }
  }

  public isOnboardingPending(): boolean {
    if (typeof localStorage === 'undefined') return false;
    return localStorage.getItem(STORAGE_KEY_ONBOARDED) === 'pending';
  }

  public setOnboardingPending(pending: boolean): void {
    if (typeof localStorage === 'undefined') return;
    if (pending) {
      localStorage.setItem(STORAGE_KEY_ONBOARDED, 'pending');
    } else {
      localStorage.setItem(STORAGE_KEY_ONBOARDED, 'done');
    }
  }

  public async register(name: string, email: string, password: string): Promise<{ success: boolean; message: string }> {
    return await api.post('/auth/register', {
      name: name.trim(),
      email: email.trim().toLowerCase(),
      password,
    });
  }

  public async login(email: string, password?: string, role?: Role): Promise<User> {
    const targetRole = role || this.currentRole;
    this.currentRole = targetRole;

    try {
      const resp = await api.post<{ success: boolean; access_token: string; user: User }>('/auth/login', {
        email: email.trim().toLowerCase(),
        password: password || '',
        role: targetRole,
      });

      if (resp && resp.user) {
        const backendRole = ((resp.user.role || targetRole) as string).toLowerCase();
        const resolvedRole: Role =
          backendRole === 'admin' || backendRole === 'reviewer' || backendRole === 'teacher'
            ? (backendRole as Role)
            : 'student';
        this.currentRole = resolvedRole;
        this.currentUser = {
          ...resp.user,
          role: resolvedRole,
        };
        if (typeof localStorage !== 'undefined') {
          localStorage.setItem(STORAGE_KEY_ROLE, resolvedRole);
          localStorage.setItem(STORAGE_KEY_USER, JSON.stringify(this.currentUser));
          if (resp.access_token) {
            localStorage.setItem(STORAGE_KEY_TOKEN, resp.access_token);
          }
        }
        return this.currentUser;
      }
    } catch (err: any) {
      throw new Error(err.message || 'Invalid credentials or user not found');
    }
    throw new Error('Authentication response was incomplete.');
  }

  public async forgotPassword(email: string): Promise<{ success: boolean; message: string; reset_link?: string; reset_token?: string }> {
    return await api.post('/auth/forgot-password', { email: email.trim().toLowerCase() });
  }

  public async resetPassword(email: string, token: string, newPassword: string): Promise<{ success: boolean; message: string }> {
    return await api.post('/auth/reset-password', {
      email: email.trim().toLowerCase(),
      token: token.trim(),
      new_password: newPassword,
    });
  }

  public async changePassword(email: string, currentPassword: string, newPassword: string): Promise<{ success: boolean; message: string }> {
    return await api.post('/auth/change-password', {
      email: email.trim().toLowerCase(),
      current_password: currentPassword,
      new_password: newPassword,
    });
  }

  public async logout(): Promise<{ serverRevoked: boolean }> {
    if (this.inFlightLogout) {
      return this.inFlightLogout;
    }

    this.inFlightLogout = (async () => {
      notifyAuthLogoutStarted();
      let serverRevoked = false;
      const csrf = getCsrfCookie();
      if (csrf && typeof fetch !== 'undefined') {
        try {
          await api.post('/auth/logout', {});
          serverRevoked = true;
        } catch {
          // Network or backend error: local state MUST still be cleared below,
          // and we honestly report serverRevoked=false.
          serverRevoked = false;
        }
      }
      this.currentUser = null;
      if (typeof localStorage !== 'undefined') {
        localStorage.removeItem(STORAGE_KEY_USER);
        localStorage.removeItem(STORAGE_KEY_TOKEN);
        localStorage.removeItem(STORAGE_KEY_ONBOARDED);
      }
      this.inFlightLogout = null;
      return { serverRevoked };
    })();

    return this.inFlightLogout;
  }
}

export const authService = new AuthService();

export const STUDENT = DEFAULT_STUDENT;
export const TEACHER = DEFAULT_TEACHER;

export function getCurrentUser(): User {
  const user = authService.getUser();
  if (user) return user;
  return authService.getRole() === 'teacher' ? DEFAULT_TEACHER : DEFAULT_STUDENT;
}

export function isAuthenticated(): boolean {
  return authService.isAuthenticated();
}

export function getRole(): Role {
  return authService.getRole();
}
