; ModuleID = 'program.ll'
source_filename = "mumei_merged"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

define i64 @helper(i64 %0) {
entry:
  %add_tmp = add i64 %0, 1
  ret i64 %add_tmp
}

define i64 @__mumei_user_main() {
entry:
  %call_helper = call i64 @helper(i64 5)
  ret i64 %call_helper
}

define i32 @main(i32 %0, ptr %1) {
entry:
  %result = call i64 @__mumei_user_main()
  %exit_code = trunc i64 %result to i32
  ret i32 %exit_code
}
