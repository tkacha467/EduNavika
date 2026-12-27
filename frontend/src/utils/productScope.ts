// Centralized Frontend Product Scope Policy (PR-03A)
// Mirrors backend/app/domain/product_scope.py.

export const SUPPORTED_GRADES = [11, 12] as const;
export type SupportedGrade = (typeof SUPPORTED_GRADES)[number];

export const EXAM_SUBJECT_ELIGIBILITY: Record<string, readonly string[]> = {
  JEE_MAIN: ['Physics', 'Chemistry', 'Mathematics'],
  JEE_ADVANCED: ['Physics', 'Chemistry', 'Mathematics'],
  NEET_UG: ['Physics', 'Chemistry', 'Biology'],
};

export function isSupportedGrade(gradeNumber: number | null | undefined): boolean {
  return gradeNumber === 11 || gradeNumber === 12;
}

export function requiresProfileCorrection(user: { grade_number?: number | null; requires_profile_correction?: boolean } | null | undefined): boolean {
  if (!user) return true;
  if (user.requires_profile_correction === true) return true;
  return !isSupportedGrade(user.grade_number);
}

export function resolveActiveGrade(user?: { grade_number?: number | null } | null): SupportedGrade {
  if (user?.grade_number === 12) return 12;
  return 11;
}
