export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    // <main> is the landmark screen-reader users jump to; without it the sign-in
    // form sits outside every landmark.
    <main className="min-h-screen flex items-center justify-center bg-offwhite px-4">
      <div className="w-full max-w-md">{children}</div>
    </main>
  );
}
