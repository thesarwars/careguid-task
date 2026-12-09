import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = "cg_session";
const PUBLIC_PATHS = ["/login"];

/** Redirect anonymous visitors to /login and signed-in users away from it. */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const signedIn = request.cookies.has(SESSION_COOKIE);
  const isPublic = PUBLIC_PATHS.some((p) => pathname === p || pathname.startsWith(`${p}/`));

  if (!signedIn && !isPublic) {
    const url = new URL("/login", request.url);
    if (pathname !== "/") url.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(url);
  }
  if (signedIn && isPublic) {
    return NextResponse.redirect(new URL("/documents", request.url));
  }
  return NextResponse.next();
}

export const config = {
  // Skip static assets and the BFF route (which answers 401 itself).
  matcher: ["/((?!api/|_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|ico)$).*)"],
};
