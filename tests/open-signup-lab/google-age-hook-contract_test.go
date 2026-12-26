// Copied into the pinned upstream Auth test package only in disposable CI.
// Uses upstream local Google userinfo fixture, not real Google credentials.
package api

import (
 "net/url"

 "github.com/supabase/auth/internal/api/provider"
 "github.com/supabase/auth/internal/models"
)

func (ts *ExternalTestSuite) TestOpportuneGoogleAgeHookDeniesNewAccount() {
 defer provider.ResetGoogleProvider()
 ts.Config.DisableSignup = false
 tokenCount, userCount := 0, 0
 server := GoogleTestSignupSetup(ts, &tokenCount, &userCount, "authcode", googleUser)
 defer server.Close()
 u := performAuthorization(ts, "google", "authcode", "")
 ts.Require().Equal("Fixture: Google subject observed; no verified age", u.Query().Get("error_description"))
 values, err := url.ParseQuery(u.Fragment)
 ts.Require().NoError(err)
 ts.Empty(values.Get("access_token"))
 ts.Empty(values.Get("refresh_token"))
 ts.Equal(1, tokenCount)
 ts.Equal(1, userCount)
 user, err := models.FindUserByEmailAndAudience(ts.API.db, "google@example.com", ts.Config.JWT.Aud)
 ts.Require().Error(err)
 ts.Nil(user)
}

func (ts *ExternalTestSuite) TestOpportuneGoogleAgeHookPreservesExistingAccount() {
 defer provider.ResetGoogleProvider()
 ts.Config.DisableSignup = false
 existing, err := ts.createUser("googleTestId", "google@example.com", "Google Test", "http://example.com/avatar", "")
 ts.Require().NoError(err)
 tokenCount, userCount := 0, 0
 server := GoogleTestSignupSetup(ts, &tokenCount, &userCount, "authcode", googleUser)
 defer server.Close()
 u := performAuthorization(ts, "google", "authcode", "")
 assertAuthorizationSuccess(ts, u, tokenCount, userCount, "google@example.com", "Google Test", "googleTestId", "http://example.com/avatar")
 after, err := models.FindUserByEmailAndAudience(ts.API.db, "google@example.com", ts.Config.JWT.Aud)
 ts.Require().NoError(err)
 ts.Equal(existing.ID, after.ID)
}
