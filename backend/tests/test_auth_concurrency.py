import asyncio
import time
from unittest import TestCase
from app.core.auth import get_current_identity
from app.core.config import Settings
from app.core.token_verifier import VerifiedIdentity

class AuthConcurrencyTests(TestCase):
 def test_waiting_for_identity_does_not_block_other_requests(self):
  identity=VerifiedIdentity(email='qa@example.test',email_verified=True,subject='qa',role='authenticated')
  class SlowVerifier:
   def verify(self,token):time.sleep(0.1);return identity
  settings=Settings(SUPABASE_URL='https://example.test',SUPABASE_PUBLISHABLE_KEY='qa',ADMIN_EMAILS='qa@example.test')
  async def scenario():
   task=asyncio.create_task(get_current_identity(authorization='Bearer test',settings=settings,verifier=SlowVerifier()))
   await asyncio.sleep(0.02)
   self.assertFalse(task.done(),'The event loop must remain responsive while verification waits')
   self.assertEqual(await task,identity)
  asyncio.run(scenario())
